"""Encrypted single-process Telegram profile. All mutations run on one event loop."""

import asyncio
import hashlib
import json
import math
import re
import secrets
import sqlite3
import time
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

import httpx
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import ai, conversation, db, knowledge, secretary
from .polling import UPDATES, Halt, Receiver

LABEL = "AI assistant · "


class CheckIn(ai.Result):
    """Additional labels confined to the local simulator."""

    intent: Literal["casual", "meal", "wellbeing", "follow-up", "invitation"]


# Match whole utterances only. Extra requests must not inherit a casual label.
CHECK_INS = [
    ("casual", "romanized_telugu", conversation.ACTIVITY),
    ("casual", "hinglish", conversation.HINDI_ACTIVITY),
    ("meal", "romanized_telugu", conversation.MEAL),
    ("wellbeing", "english", r"(?:hey )?(?:are |r )?(?:you|u) (?:ok(?:ay)?|alright)"),
    ("follow-up", "english", r"(?:is there )?anything else"),
    ("invitation", "hinglish", r"(?:idhar|yahan) (?:aao|ao|aoa)(?: e(?:k|kh) bh?a+r)?"),
]
TEMPLATES = {
    "casual": (
        "Just replying to your message.",
        "Nee message ki reply isthunna.",
        "Abhi tumhare message ka reply kar raha hoon.",
        "నీ మెసేజ్‌కి రిప్లై ఇస్తున్నా.",
        "अभी तुम्हारे मैसेज का जवाब दे रहा हूँ।",
    ),
    "meal": (
        "Thanks for checking in!",
        "Adiginanduku thanks!",
        "Poochne ke liye thanks!",
        "అడిగినందుకు థాంక్స్!",
        "पूछने के लिए शुक्रिया!",
    ),
    "wellbeing": (
        "I appreciate you checking in.",
        "Adiginanduku thanks ra.",
        "Poochne ke liye shukriya.",
        "అడిగినందుకు ధన్యవాదాలు.",
        "पूछने के लिए शुक्रिया।",
    ),
    "follow-up": (
        "Which part would you like more detail on?",
        "Deni gurinchi inka vivaralu kavali?",
        "Kis baare mein aur jaanna hai?",
        "దేని గురించి ఇంకా వివరాలు కావాలి?",
        "किस बारे में और जानना है?",
    ),
    "invitation": (
        "What’s up? Can you tell me here?",
        "Emayindi? Ikkade cheppagalava?",
        "Kya hua? Yahin bata sakte ho?",
        "ఏమైంది? ఇక్కడే చెప్పగలవా?",
        "क्या हुआ? यहीं बता सकते हो?",
    ),
}
LANGUAGES = ("english", "romanized_telugu", "hinglish", "telugu", "hindi")


def simulate_reply(text, language):
    kind = ai.classify(text)
    if kind == "unknown":
        normalized = conversation.clean(text)
        for intent, detected, pattern in CHECK_INS:
            if re.fullmatch(pattern, normalized):
                lang = detected if language == "match" else language
                reply = TEMPLATES[intent][LANGUAGES.index(lang)]
                return CheckIn(
                    intent=intent,
                    language=lang,
                    risk_level="low",
                    confidence=0.8,
                    suggested_action="draft",
                    requires_approval=True,
                    reply=reply,
                )
        if conversation.recruiting(text):
            kind = "recruitment"
    return ai.mock(text, kind, language)


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    mode: Literal[
        "Disabled", "Draft only", "Auto reply", "Manual approval", "Paused"
    ] = "Disabled"
    excluded: bool = False
    secretary: bool = False
    relationship: Literal["Friend", "Colleague", "Recruiter", "Other"] = "Other"
    simple_greetings: bool = False
    casual_replies: bool = False
    assistant_name: str = Field(
        "J.A.R.V.I.S", min_length=1, max_length=36, pattern=r"^[\p{L}][\p{L} .'-]*$"
    )
    owner_name: str = Field("", max_length=50, pattern=r"^[\p{L} .'-]*$")
    public_facts: str = Field("", max_length=360)
    github: str = Field(
        "", max_length=39, pattern=r"^(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)?$"
    )
    instructions: str = Field("", max_length=180)
    language: Literal[
        "match", "english", "telugu", "hindi", "hinglish", "romanized_telugu"
    ] = "match"
    memory: int = Field(0, ge=0, le=3)
    hourly: int = Field(3, ge=1, le=20)
    cooldown: int = Field(60, ge=10, le=3600)
    start: int = Field(0, ge=0, le=23)
    end: int = Field(24, ge=1, le=24)
    weekends: bool = True


class Profile:
    def __init__(self, path, password, initial=None):
        if len(password) < 16:
            raise Halt("Use a longer profile passphrase")
        self.conn = sqlite3.connect(path, timeout=0)
        self.conn.execute("PRAGMA locking_mode=EXCLUSIVE")
        self.conn.execute("BEGIN EXCLUSIVE")
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY, salt BLOB, data BLOB)"
        )
        row = self.conn.execute("SELECT salt,data FROM profile WHERE id=1").fetchone()
        self.salt = row[0] if row else secrets.token_bytes(16)
        self.cipher = AESGCM(
            hashlib.scrypt(
                password.encode(),
                salt=self.salt,
                n=2**15,
                r=8,
                p=1,
                dklen=32,
                maxmem=67108864,
            )
        )
        if row:
            self.data = json.loads(
                self.cipher.decrypt(row[1][:12], row[1][12:], b"selective-v1")
            )
        else:
            if not initial:
                raise Halt("Missing profile")
            self.data = dict(
                initial,
                rules={},
                high={},
                history={},
                sent={},
                offset=None,
                last=0,
                connection=None,
                stop=True,
                uncertain={},
                usage={},
                revision=0,
            )
        self.save()

    def save(self):
        nonce = secrets.token_bytes(12)
        blob = nonce + self.cipher.encrypt(
            nonce, json.dumps(self.data).encode(), b"selective-v1"
        )
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO profile VALUES(1,?,?)", (self.salt, blob)
            )


class Start(BaseModel):
    revision: int


class Change(BaseModel):
    contact: str = Field(pattern=r"^[1-9][0-9]{0,15}$")
    rule: Rule
    revision: int


class InboxAction(BaseModel):
    ticket: str
    action: Literal["dismiss", "remind", "send"]
    text: str = Field("", max_length=600)


class Decision(BaseModel):
    ticket: str
    approve: bool
    text: str = Field("", max_length=700)


class Example(BaseModel):
    contact: str = Field(pattern=r"^[1-9][0-9]{0,15}$")
    text: str = Field(min_length=1, max_length=600)
    outgoing: bool = False


class Selective(Receiver):
    def __init__(
        self, store, transport=None, nim_transport=None, *, live=False, continuous=False
    ):
        self.store = store
        s = self.s = store.data
        if (
            s["live"] != live
            or ai.cfg.llm_provider != "mock"
            or ai.cfg.automation_enabled
            or not ai.cfg.dry_run
            or ai.cfg.nvidia_model != ai.LIGHTNING
            or ai.cfg.nvidia_max_output_tokens != 256
        ):
            raise Halt("Unsafe profile or model configuration")
        if continuous and (not live or not s["connection"]):
            raise Halt("Continuous mode requires an existing pinned live connection")
        self.continuous = continuous
        self.pilot = live and not continuous
        self.live = live
        self.queue = asyncio.Queue(maxsize=50)
        if not live:
            transport = transport or httpx.MockTransport(self.simulate)
            if not isinstance(transport, httpx.MockTransport) or (
                nim_transport and not isinstance(nim_transport, httpx.MockTransport)
            ):
                raise Halt("Offline transport required")
        super().__init__(s["token"], s["owner"], s["tester"], transport)
        self.nim = (
            ai.Nim(
                ai.cfg.model_copy(
                    update=dict(
                        llm_provider="nim", nvidia_api_key=ai.SecretStr(s["key"])
                    )
                ),
                nim_transport,
            )
            if live or nim_transport
            else None
        )
        self.connection = s["connection"]
        self.offset = s["offset"] if time.time() - s["last"] < 6 * 86400 else None
        self.stopped = True
        self.status = "Stopped · explicit start required"
        self.cards = {}
        self.last_plans = {}
        self.jobs = set()
        self.client = None
        self.seq = max([int(time.time()), *s["high"].values(), s["offset"] or 0])
        self.attempted = False
        self.dispatched = False
        self.deadline = 0

        self.s["stop"] = True
        self.store.save()

    async def simulate(self, req):
        method = req.url.path.split("/")[-1]
        data = json.loads(req.content)
        if method == "getUpdates":
            try:
                result = [await asyncio.wait_for(self.queue.get(), 2)]
            except TimeoutError:
                result = []
        elif method == "getMe":
            result = dict(
                id=self.bot_id,
                is_bot=True,
                username="LokeshSocialPilotBot",
                can_connect_to_business=True,
            )
        elif method == "getWebhookInfo":
            result = {"url": ""}
        elif method == "getBusinessConnection":
            result = dict(
                id="local",
                user=dict(id=self.owner),
                is_enabled=True,
                rights=dict(can_reply=True),
            )
        elif method == "sendMessage":
            result = dict(
                message_id=1,
                chat=dict(id=data["chat_id"]),
                business_connection_id="local",
                text=data["text"],
            )
        else:
            raise Halt("Unexpected method")
        return httpx.Response(200, json=dict(ok=True, result=result))

    def stop(self, reason="Stopped"):
        super().stop(reason)
        self.cards.clear()
        self.last_plans.clear()
        self.s["stop"] = True
        self.s["revision"] += 1
        self.store.save()
        for task in self.jobs.copy():
            if task != asyncio.current_task():
                task.cancel()

    def rule(self, k):
        if self.live and k != str(self.sender):
            return None
        return Rule(**self.s["rules"][k]) if k in self.s["rules"] else None

    def configure(self, change):
        k = change.contact
        if change.revision != self.s["revision"]:
            raise HTTPException(409)
        if (
            int(k) in (self.owner, self.bot_id)
            or int(k) >= 2**52
            or (self.live and k != str(self.sender))
            or (len(self.s["rules"]) >= 100 and k not in self.s["rules"])
        ):
            raise HTTPException(403)
        for field in (
            change.rule.assistant_name,
            change.rule.owner_name,
            change.rule.github,
            change.rule.public_facts,
        ):
            if field and (
                not self.safe(field)
                or re.search(
                    r"nvapi-|PRIVATE KEY|[0-9]{6,}:[a-zA-Z0-9_-]{20,}", field, re.I
                )
            ):
                raise HTTPException(422)
        if (
            change.rule.secretary
            and (not change.rule.memory or not change.rule.owner_name.strip())
            and change.rule.mode not in ("Paused", "Disabled")
            and not change.rule.excluded
        ):
            raise HTTPException(422)
        if (
            not change.rule.secretary
            or change.rule.excluded
            or change.rule.mode == "Disabled"
            or change.rule.owner_name != getattr(self.rule(k), "owner_name", "")
        ):
            self.s.get("inbox", {}).pop(k, None)
        self.cards.pop(k, None)
        self.last_plans.pop(k, None)
        self.s["history"].pop(k, None)
        self.s["rules"][k] = change.rule.model_dump()
        self.s["revision"] += 1
        self.store.save()

    def eligible(self, k, card):
        r = self.rule(k)
        now = time.time()
        if (
            not r
            or r.excluded
            or r.mode in ("Disabled", "Paused")
            or self.stopped
            or self.s["stop"]
            or not self.client
            or k in self.s["uncertain"]
            or self.cards.get(k) is not card
            or now >= self.deadline
            or not 0 <= now - card["date"] < 300
        ):
            return False
        dt = datetime.fromtimestamp(now, ZoneInfo("Asia/Kolkata"))
        if not r.weekends and dt.weekday() > 4:
            return False
        if not (
            r.start <= dt.hour < r.end
            if r.start <= r.end
            else dt.hour >= r.start or dt.hour < r.end
        ):
            return False
        recent = [t for t in self.s["sent"].get(k, []) if now - t < 3600]
        if len(recent) >= r.hourly or (recent and now - recent[-1] < r.cooldown):
            if (not self.live or self.continuous) and card["state"] == "queued":
                card["retry_at"] = max(
                    recent[-1] + r.cooldown,
                    recent[-r.hourly] + 3600 if len(recent) >= r.hourly else 0,
                )
                if not self.live:
                    preview = simulate_reply(card["text"], r.language)
                    card.update(intent=preview.intent, language=preview.language)
                    if preview.intent != "unknown" and self.safe(preview.reply):
                        card["reply"] = LABEL + preview.reply
                card["state"] = (
                    "hourly limit reached"
                    if len(recent) >= r.hourly
                    else "waiting for cooldown"
                    if self.continuous
                    and r.mode == "Auto reply"
                    and card["retry_at"] - card["date"] < 300
                    else "cooldown active"
                )
            return False
        return True

    def incoming(self, u):
        change = u.get("business_connection")
        if change:
            if change["user"]["id"] != self.owner:
                return
            if (
                not change.get("is_enabled")
                or not (change.get("rights") or {}).get("can_reply")
                or (self.connection and self.connection != change["id"])
            ):
                raise Halt("Connection revoked or replaced")
            self.connection = change["id"]
            return
        kind = next((name for name in UPDATES[1:] if name in u), None)
        if not kind:
            return
        m = u[kind]
        chat = m["chat"]
        k = str(chat.get("id"))
        r = self.rule(k)
        if (
            not r
            or r.excluded
            or r.mode in ("Disabled", "Paused")
            or chat.get("type") != "private"
        ):
            return
        cid = m.get("business_connection_id")
        if not cid or (self.connection and cid != self.connection):
            raise Halt("Unexpected business connection")
        if kind == "deleted_business_messages":
            self.cards.pop(k, None)
            self.last_plans.pop(k, None)
            self.s["history"].pop(k, None)
            self.s.get("inbox", {}).pop(k, None)
            self.s["high"][k] = max([self.s["high"].get(k, 0), *m["message_ids"]])
            return
        sender = m.get("from") or {}
        if (
            m.get("sender_business_bot")
            or sender.get("is_bot") is not False
            or m.get("via_bot")
        ):
            return
        mid = m["message_id"]
        if kind == "edited_business_message":
            self.cards.pop(k, None)
            self.last_plans.pop(k, None)
            self.s["history"].pop(k, None)
            self.s.get("inbox", {}).pop(k, None)
            self.s["high"][k] = max(mid, self.s["high"].get(k, 0))
            return
        if mid <= self.s["high"].get(k, 0):
            return
        if sender.get("id") == self.owner:
            self.s["high"][k] = mid
            self.configure(
                Change(
                    contact=k,
                    rule=r.model_copy(update={"mode": "Paused"}),
                    revision=self.s["revision"],
                )
            )
            return
        if sender.get("id") != int(k):
            return
        self.s["high"][k] = mid
        previous = self.cards.pop(k, None)
        text = m.get("text", "").strip()
        if (
            not text
            or len(text) > 600
            or text.startswith((LABEL, "/"))
            or m.get("forward_origin")
            or not self.safe(text)
            or m["date"] < self.started
        ):
            return
        self.connection = cid
        card = dict(
            text=text,
            date=m["date"],
            mid=mid,
            ticket=secrets.token_urlsafe(),
            state="queued",
            reply="",
        )
        if (
            self.continuous
            and r.memory
            and previous
            and previous["state"]
            in (
                "queued",
                "waiting for cooldown",
                "generating",
                "waiting for takeover",
                "review required",
            )
            and 0 <= card["date"] - previous["date"] < 180
            and self.safe(previous["text"])
            and ai.classify(previous["text"]) == "unknown"
        ):
            fragments = previous.get("fragments", [])[:]
            if conversation.clean(previous["text"]) != conversation.clean(text):
                fragments.append(previous["text"][:100])
            card["fragments"] = fragments[-min(3, r.memory) :]
        self.cards[k] = card
        allowed = self.eligible(k, card)
        if (
            self.continuous
            and r.secretary
            and r.memory
            and (allowed or card["state"] == "waiting for cooldown")
        ):
            secretary.record(
                self.s.setdefault("inbox", {}).setdefault(k, []),
                card,
                r.memory,
                r.owner_name,
                self.last_plans.get(k),
            )
        if not allowed:
            if card["state"] == "queued":
                self.cards.pop(k)
            return
        return k, card

    async def batch(self):
        args = dict(timeout=15, limit=50, allowed_updates=list(UPDATES))
        for card in self.cards.values():
            if card["state"] == "waiting for cooldown":
                args["timeout"] = min(
                    args["timeout"], max(0, math.ceil(card["retry_at"] - time.time()))
                )
        if self.offset is not None:
            args["offset"] = self.offset
        updates = await self.call(self.client, "getUpdates", **args)
        todo = []
        for u in updates:
            uid = u["update_id"]
            if self.offset is not None and uid < self.offset:
                continue
            item = self.incoming(u)
            if item:
                todo.append(item)
            self.offset = uid + 1
            self.s.update(offset=self.offset, last=time.time())
        if updates:
            self.store.save()
        if self.connection:
            await self.check(self.client, self.connection)
            self.s["connection"] = self.connection
            if updates:
                self.store.save()
        # Apply newer updates and owner pauses before releasing a pending turn.
        for k, card in list(self.cards.items()):
            if (
                card["state"] == "waiting for cooldown"
                and time.time() >= card["retry_at"]
            ):
                card.pop("retry_at")
                card["state"] = "queued"
                if self.eligible(k, card):
                    todo.append((k, card))
                elif card["state"] == "queued":
                    card["state"] = "expired or ineligible"
        for k, card in todo:
            if self.eligible(k, card):
                if len(self.jobs) >= 8:
                    card["state"] = "busy · skipped"
                    continue
                job = asyncio.create_task(self.process(k, card))
                self.jobs.add(job)
                job.add_done_callback(self.jobs.discard)

    async def run(self):
        try:
            async with self.transport or httpx.AsyncHTTPTransport(
                trust_env=False, retries=0
            ) as client:
                self.client = client
                await self.preflight(client)
                if self.connection:
                    await self.check(client, self.connection)
                self.status = (
                    "Polling · continuous · pinned tester only"
                    if self.continuous
                    else "Polling · one-contact live pilot"
                    if self.live
                    else "Polling · simulation only"
                )
                self.deadline = time.time() + 300 if self.pilot else float("inf")
                async with asyncio.timeout(300 if self.pilot else None):
                    polls = 0
                    while not self.stopped:
                        if self.pilot and polls >= 40:
                            self.stop("Pilot poll limit reached")
                            return
                        polls += 1
                        await self.batch()
        except TimeoutError:
            self.stop("Pilot expired")
        except Halt as e:
            self.stop(str(e))
        except Exception:
            self.stop("Polling failed · stopped")
        finally:
            self.client = None
            if not self.stopped:
                self.stop()
            await asyncio.gather(*self.jobs, return_exceptions=True)

    async def usage(self):
        day = db.today()
        if not self.live:
            return self.s["usage"].get(day, dict(attempts=0, tokens=0))
        async with db.engine.begin() as c:
            await c.run_sync(db.usage.create, checkfirst=True)
            row = (
                await c.execute(db.usage.select().where(db.usage.c.id == day))
            ).first()
            return (
                dict(attempts=row.attempts, tokens=row.tokens)
                if row
                else dict(attempts=0, tokens=0)
            )

    async def process(self, k, card):
        try:
            r = self.rule(k)
            await self.check(self.client, self.connection)
            if not self.eligible(k, card):
                return
            day = db.today()
            limit = ai.cfg.nvidia_daily_request_limit

            async def reserve():
                if not self.eligible(k, card) or (self.pilot and self.attempted):
                    return False
                if self.live:
                    self.attempted = True
                    await self.usage()
                    return (
                        self.eligible(k, card)
                        and await db.count(day, limit)
                        and self.eligible(k, card)
                    )
                usage = self.s["usage"].setdefault(day, dict(attempts=0, tokens=0))
                if usage["attempts"] >= limit:
                    return False
                usage["attempts"] += 1
                self.store.save()
                return True

            if self.pilot and self.attempted:
                card["state"] = "Pilot inference limit reached"
                return
            card["state"] = "generating"
            text = card["text"]
            if not self.safe(text) or (
                r.instructions and not self.safe(r.instructions)
            ):
                card["state"] = "blocked"
                return
            if card.get("decision_needed"):
                card.update(
                    state="review required",
                    reason="Choose a movie, time or venue in the owner inbox",
                    reply="",
                )
                return
            owner = re.escape(r.owner_name.strip()) if r.owner_name.strip() else r"(?!)"
            direct_profile = re.fullmatch(
                r"(?:please\s+)?(?:(?:can|could|would)\s+you\s+)?(?:please\s+)?"
                r"(?:(?:share|send|show|give)(?:\s+me)?\s+)?"
                rf"(?:(?:your|his|her|their|the|{owner}(?:['’]s)?)\s+)?"
                r"git\s*hub(?:\s+(?:profile|account))?(?:\s+(?:link|url))?"
                r"(?:\s+please)?[?!.]*",
                " ".join(text.split()),
                re.I,
            )
            if self.nim and direct_profile and not r.github:
                card.update(
                    state="review required",
                    reply="",
                    reason="No GitHub username saved for this contact. Stop polling, save Shareable GitHub username and request a new message",
                )
                return
            if self.nim:
                payload = dict(
                    message=text,
                    instructions=r.instructions,
                    language=r.language,
                    history=list(self.s["history"].get(k, [])[-r.memory :])
                    if r.memory
                    else [],
                    profile=dict(
                        assistant=r.assistant_name,
                        owner=r.owner_name.strip(),
                        facts=r.public_facts,
                        github=r.github,
                    ),
                )
                if self.continuous and r.secretary:
                    item = next(
                        (
                            x
                            for x in self.s.get("inbox", {}).get(k, [])
                            if x["ticket"] == card.get("request_id")
                        ),
                        None,
                    )
                    payload["secretary"] = dict(
                        relationship=r.relationship,
                        kind=item["kind"] if item else "",
                        notes=[x[:100] for x in item["lines"][:-1]] if item else [],
                    )
                    if item and item.get("owner_reply"):
                        payload["secretary"]["previous_owner_reply"] = item[
                            "owner_reply"
                        ]
                    while (
                        payload["secretary"]["notes"]
                        and len(
                            json.dumps({**payload, "history": []}, ensure_ascii=False)
                        )
                        > ai.cfg.input_limit
                    ):
                        payload["secretary"]["notes"].pop(0)
                if card.get("fragments"):
                    payload["unanswered"] = list(card["fragments"])
                    while (
                        payload["unanswered"]
                        and len(json.dumps(payload, ensure_ascii=False))
                        > ai.cfg.input_limit
                    ):
                        payload["unanswered"].pop(0)
                    if not payload["unanswered"]:
                        payload.pop("unanswered")
                while (
                    payload["history"]
                    and len(json.dumps(payload, ensure_ascii=False))
                    > ai.cfg.input_limit
                ):
                    payload["history"].pop(0)
                if len(json.dumps(payload, ensure_ascii=False)) > ai.cfg.input_limit:
                    raise ai.Unavailable
                if self.live and self.continuous and k == str(self.sender):
                    extra = await knowledge.lookup(k, payload)
                    if not self.eligible(k, card):
                        return
                    if extra and self.safe(extra):
                        payload["profile"]["facts"] = (
                            r.public_facts + " " + extra
                        ).strip()
                        if (
                            len(json.dumps(payload, ensure_ascii=False))
                            > ai.cfg.input_limit
                        ):
                            payload["profile"]["facts"] = r.public_facts
                out, tokens = await self.nim.infer(
                    payload, reserve, single=True, ordinary=True
                )
                if self.live:
                    await db.count(day, limit, tokens)
                else:
                    self.s["usage"][day]["tokens"] += tokens
            else:
                if not await reserve():
                    raise ai.Unavailable
                out = simulate_reply(text, r.language)
            if not self.eligible(k, card):
                return
            card.update(intent=out.intent, language=out.language)
            if (
                out.suggested_action != "draft"
                or out.risk_level != "low"
                or out.intent in ("spam", "suspicious")
                or not self.safe(out.reply)
            ):
                card["state"] = "blocked"
                return
            if self.nim:
                out = secretary.owner_draft(payload, out)
                reason = conversation.profile_issue(
                    payload, out.reply
                ) or conversation.issue(payload, out)
                if reason:
                    card.update(state="review required", reason=reason, reply="")
                    return
            # Keep only a complete greeting from an otherwise validated draft.
            # Never synthesize a replacement, retry inference or release a held card.
            if (
                self.continuous
                and r.mode == "Auto reply"
                and r.simple_greetings
                and out.intent == "casual"
                and not out.requires_approval
                and out.confidence >= 0.5
                and re.fullmatch(conversation.GREETING, conversation.clean(text))
            ):
                name = re.escape(r.assistant_name.strip().rstrip("."))
                owner = re.escape(r.owner_name.strip()) or r"(?!)"
                greeting = re.fullmatch(
                    rf"({conversation.GREETING}[!.]+)\s+"
                    rf"(?:(?:I['’]m|I am) {name}\.?, "
                    rf"(?:(?:your |an |the )?AI assistant(?: for {owner})?|{owner}['’]s AI assistant)[!.]\s*)?"
                    rf"(?:[^.!?\n]+\?)?",
                    out.reply.strip(),
                    re.I | re.ASCII,
                )
                if greeting:
                    shortened = out.model_copy(update={"reply": greeting[1]})
                    if self.safe(shortened.reply) and not conversation.issue(
                        payload, shortened
                    ):
                        out = shortened
            github_request = bool(r.github and re.search(r"\bgit\s*hub\b", text, re.I))
            reply = out.reply.strip()
            fallback = (
                direct_profile
                and r.github
                and (
                    reply.count("[GITHUB]") != 1
                    or re.search(r"\b(?:my|mine|our)\b", reply, re.I)
                )
            )
            if fallback:
                reply = "https://github.com/" + r.github
            elif "[GITHUB]" in reply:
                if not github_request or reply.count("[GITHUB]") != 1:
                    card.update(
                        state="review required",
                        reason="Unapproved profile link",
                        reply="",
                    )
                    return
                reply = (
                    reply.replace("[GITHUB]", "").strip()
                    + "\nhttps://github.com/"
                    + r.github
                ).strip()
            screening_text = (text, "GitHub profile" if fallback else out.reply)
            if github_request and (fallback or "[GITHUB]" in out.reply):
                # Exempt only the approved handle and the term GitHub account.
                screening_text = tuple(
                    re.sub(
                        r"\bgit\s*hub\s+account\b",
                        "GitHub",
                        re.sub(
                            r"(?<![\w-])" + re.escape(r.github) + r"(?![\w-])",
                            "",
                            value,
                            flags=re.I,
                        ),
                        flags=re.I,
                    )
                    for value in screening_text
                )
            card.update(reply=LABEL + reply, state=r.mode)
            if r.mode == "Auto reply":
                hold = ""
                if self.nim:
                    topic = conversation.topic(text)
                    if (
                        not r.secretary
                        and out.intent == "casual"
                        and secretary.owner_intent(payload) == "proposal"
                        and secretary.logistics_question(
                            conversation.clean(out.reply), out.reply
                        )
                    ):
                        topic = "general"
                    if payload.get("secretary") and (
                        card.get("request_id")
                        or topic in ("meal", "invitation")
                        or secretary.availability(text)
                    ):
                        if out.intent == "casual" and secretary.safe_response(
                            payload, out.reply
                        ):
                            topic = "general"
                            if payload["secretary"]["kind"] == "Invitation":
                                # Only complete clock times are exempt from the number check.
                                screening_text = (
                                    re.sub(
                                        r"(?<![\w:])(?:0?[1-9]|1[0-2])(?::[0-5]\d)?\s*(?:am|pm)\b",
                                        "time",
                                        text,
                                        flags=re.I,
                                    ),
                                    out.reply,
                                )
                        else:
                            hold = "Owner decision needed. Check your inbox or reply manually"
                    if (
                        self.continuous
                        and out.intent == "casual"
                        and conversation.assistant_boundary(topic, out.reply)
                        and (
                            conversation.single_meal(text)
                            or re.fullmatch(
                                conversation.INVITE, conversation.clean(text)
                            )
                        )
                    ):
                        # Only a standalone AI capability statement can use casual rules.
                        topic = "general"
                    if out.requires_approval:
                        hold = "The model requested human approval"
                    elif topic in (
                        "family",
                        "location",
                        "invitation",
                        "meal",
                        "activity",
                    ):
                        hold = "Personal messages require review"
                    elif re.fullmatch(conversation.GREETING, conversation.clean(text)):
                        if not r.simple_greetings:
                            hold = "Simple greetings are off"
                        elif out.intent != "casual" or not re.fullmatch(
                            conversation.GREETING, conversation.clean(out.reply)
                        ):
                            hold = "Only a simple greeting in both directions can be sent automatically"
                    elif out.intent == "casual":
                        if not self.continuous or not r.casual_replies:
                            hold = "Casual conversation is off. Simple greetings cover greetings alone"
                        elif out.confidence < 0.8:
                            hold = "Low confidence for casual conversation"
                        elif topic not in ("general", "greeting") or any(
                            ai.classify(t) != "unknown"
                            or re.search(
                                r"[@\d]|\b(?:address|salary|payment|medical|health|emergency|location|account|transfer|loan|money|password|meet|promise)\b",
                                t,
                                re.I,
                            )
                            for t in screening_text
                        ):
                            hold = "Sensitive or non-casual content needs review"
                    elif topic == "greeting":
                        hold = "Unexpected greeting classification"
                if (
                    hold
                    or out.intent
                    in (
                        "advertising",
                        "unknown",
                        "invitation",
                        "follow-up",
                        "wellbeing",
                    )
                    or ai.classify(text) == "advertising"
                    or out.confidence < 0.5
                ):
                    card["state"] = "review required"
                    if hold:
                        card["reason"] = hold
                else:
                    if self.live:
                        card["state"] = "waiting for takeover"
                        await asyncio.sleep(3)
                    await self.send(k, card)
        except Halt:
            self.stop("Permission refresh failed")
        except Exception:
            card["state"] = "blocked · no retry"

    def safe(self, text):
        return (
            bool(text.strip())
            and len(text) <= 700
            and ai.classify(text) not in ("spam", "suspicious")
            and not any(x in text for x in [self.s["token"], self.s["key"]])
        )

    async def send(self, k, card):
        if not self.eligible(k, card) or self.rule(k).mode not in (
            "Manual approval",
            "Auto reply",
        ):
            return
        card["state"] = "checking"
        await self.check(self.client, self.connection)
        if not self.eligible(k, card) or (self.pilot and self.dispatched):
            return
        self.dispatched = True
        s = self.s
        s["uncertain"][k] = card["mid"]
        s["sent"][k] = (s["sent"].get(k, []) + [time.time()])[-20:]
        self.store.save()
        card["state"] = "uncertain · never retry"
        try:
            result = await self._post(
                self.client,
                "sendMessage",
                dict(
                    chat_id=int(k),
                    business_connection_id=self.connection,
                    text=card["reply"],
                    reply_parameters=dict(
                        message_id=card["mid"], allow_sending_without_reply=False
                    ),
                    link_preview_options=dict(is_disabled=True),
                ),
            )
            if (
                result["chat"]["id"] != int(k)
                or result["business_connection_id"] != self.connection
                or result["text"] != card["reply"]
                or result["message_id"] <= 0
            ):
                if self.continuous:
                    self.stop("Uncertain delivery · verify Telegram before restart")
                return
        except Exception:
            if self.continuous:
                self.stop("Uncertain delivery · verify Telegram before restart")
            return
        del s["uncertain"][k]
        if self.cards.get(k) is card and not self.stopped:
            card["state"] = "accepted" if self.live else "simulated"
            for item in s.get("inbox", {}).get(k, []):
                if item["ticket"] == card.get("request_id"):
                    if card.get("owner_action"):
                        if item["kind"] == "Invitation":
                            self.last_plans[k] = dict(
                                date=item["date"],
                                mid=item["mid"],
                                lines=item["lines"],
                                owner_reply=card["reply"][len(LABEL) :][:90],
                            )
                        s["inbox"][k].remove(item)
                    else:
                        item["asked"] = "?" in card["reply"]
                    break
            depth = self.rule(k).memory
            if depth:
                turn = card["text"][:90]
                if card.get("fragments"):
                    turn = " / ".join(card["fragments"] + [turn])[-180:]
                s["history"][k] = (
                    s["history"].get(k, []) + [[turn, card["reply"][:90]]]
                )[-depth:]
        self.store.save()

    def inbox_snapshot(self):
        k = str(self.sender)
        card = self.cards.get(k, {})
        sent = self.s["sent"].get(k, [])
        rule = self.rule(k)
        now = time.time()
        return [
            dict(
                item,
                due=bool(item.get("remind") and item["remind"] <= now),
                ready=bool(
                    rule
                    and rule.mode in ("Auto reply", "Manual approval")
                    and card.get("request_id") == item["ticket"]
                    and card["state"]
                    in ("accepted", "review required", "Manual approval")
                    and self.eligible(k, card)
                ),
                wait=max(0, math.ceil(sent[-1] + rule.cooldown - now))
                if sent and rule
                else 0,
            )
            for item in self.s.get("inbox", {}).get(k, [])
        ]

    async def inbox_action(self, data):
        if not self.continuous:
            raise HTTPException(403)
        k = str(self.sender)
        items = self.s.get("inbox", {}).get(k, [])
        item = next((x for x in items if x["ticket"] == data.ticket), None)
        if not item:
            raise HTTPException(409)
        if data.action == "remind":
            item["remind"] = time.time() + 600
            self.store.save()
            return
        card = self.cards.get(k, {})
        if data.action == "dismiss":
            if card.get("request_id") == data.ticket:
                self.cards.pop(k, None)
            items.remove(item)
            self.store.save()
            return
        if not any(
            x["ticket"] == data.ticket and x["ready"] for x in self.inbox_snapshot()
        ) or not self.safe(data.text):
            raise HTTPException(409)
        card.update(
            owner_action=True,
            reply=LABEL + data.text.strip(),
            ticket=secrets.token_urlsafe(),
            state="waiting for takeover",
        )
        try:
            await asyncio.sleep(3)
            await self.send(k, card)
        except Halt:
            self.stop("Permission check failed")
        if card["state"] != "accepted":
            raise HTTPException(409)

    async def snapshot(self):
        return dict(
            receiver=self.status,
            selective=dict(
                live=self.live,
                attempted=self.attempted,
                continuous=self.continuous,
                inbox=self.inbox_snapshot() if self.continuous else [],
                stopped=self.stopped,
                revision=self.s["revision"],
                rules=self.s["rules"],
                usage=await self.usage(),
                limit=ai.cfg.nvidia_daily_request_limit,
                uncertain=list(self.s["uncertain"]),
                cards={
                    k: (
                        dict(v, wait=max(0, math.ceil(v["retry_at"] - time.time())))
                        if "retry_at" in v
                        else v
                    )
                    for k, v in self.cards.items()
                    if 0 <= time.time() - v["date"] < 300
                },
                tester=str(self.sender),
            ),
            contacts=[],
            events=[],
            usage=[],
            rules=dict(stop=self.stopped, timezone="Asia/Kolkata"),
        )

    def routes(self, app, owner):
        from fastapi import APIRouter

        api = APIRouter(prefix="/api/v1/selective", dependencies=[Depends(owner)])

        @api.post("/rule")
        async def rule(change: Change):
            if (
                self.live
                and not self.stopped
                and not (
                    change.rule.excluded or change.rule.mode in ("Paused", "Disabled")
                )
            ):
                raise HTTPException(409)
            self.configure(change)

        @api.post("/start")
        async def start(data: Start):
            if data.revision != self.s["revision"]:
                raise HTTPException(409)
            if (
                not self.stopped
                or (self.task and (self.live or not self.task.done()))
                or self.s["uncertain"]
            ):
                raise HTTPException(409)
            if self.live:
                r = self.rule(str(self.sender))
                if not r or r.excluded or r.mode in ("Disabled", "Paused"):
                    raise HTTPException(403)
            self.queue = asyncio.Queue(maxsize=50)
            self.started = None
            self.stopped = self.s["stop"] = False
            self.status = "Checking connection"
            self.store.save()
            self.task = asyncio.create_task(self.run())

        @api.post("/example")
        async def example(data: Example):
            if self.live or self.stopped or not self.started or self.queue.full():
                raise HTTPException(409)
            self.seq += 1
            uid = int(data.contact)
            self.queue.put_nowait(
                dict(
                    update_id=self.seq,
                    business_message={
                        "chat": dict(id=uid, type="private"),
                        "from": dict(
                            id=self.owner if data.outgoing else uid, is_bot=False
                        ),
                        "message_id": self.seq,
                        "business_connection_id": "local",
                        "date": int(time.time()),
                        "text": data.text,
                    },
                )
            )

        @api.post("/inbox")
        async def inbox(data: InboxAction):
            return await self.inbox_action(data)

        @api.post("/decision")
        async def decide(data: Decision):
            for k, card in self.cards.items():
                if card["ticket"] != data.ticket:
                    continue
                if card["state"] not in (
                    "Manual approval",
                    "Draft only",
                    "review required",
                ) or not self.eligible(k, card):
                    break
                if not data.approve:
                    self.cards.pop(k)
                    return
                if card["state"] != "Manual approval" or not self.safe(data.text):
                    raise HTTPException(403)
                card.update(
                    reply=LABEL + data.text.strip(), ticket=secrets.token_urlsafe()
                )
                try:
                    if self.live:
                        card["state"] = "waiting for takeover"
                        await asyncio.sleep(3)
                    await self.send(k, card)
                except Halt:
                    self.stop("Permission check failed")
                return
            raise HTTPException(409)

        @api.post("/resolve/{k}")
        async def resolve(k: str):
            if not self.stopped or k not in self.s["uncertain"] or self.jobs:
                raise HTTPException(409)
            del self.s["uncertain"][k]
            self.store.save()

        app.include_router(api)
