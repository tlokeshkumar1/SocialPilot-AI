import asyncio
import hashlib
import re
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal
from weakref import WeakValueDictionary
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, text

from . import ai, db, ig_telugu, knowledge, telegram
from .providers import Incoming


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Rules(Strict):
    retention_days: int = Field(30, ge=1, le=365)
    revision: int = 0
    stop: bool = False
    unknown: bool = False
    reject_ads: bool = False
    vacation: bool = False
    weekends: bool = True
    start: int = Field(0, ge=0, le=23)
    end: int = Field(24, ge=1, le=24)
    timezone: str = "Asia/Kolkata"
    platforms: list[Literal["demo", "telegram", "instagram", "business"]] = ["demo"]
    memory: bool = False

    @field_validator("timezone")
    @classmethod
    def valid(cls, v):
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Invalid timezone")
        return v


class Contact(Strict):
    revision: int = 0
    mode: Literal["DISABLED", "DRAFT_ONLY", "AUTO_REPLY", "CUSTOM_RULE", "PAUSED"] = (
        "DISABLED"
    )
    excluded: bool = False
    takeover: bool = False
    personality: str = Field("Professional", max_length=240)
    topics: list[Literal["recruitment", "business", "unknown", "advertising"]] = [
        "recruitment",
        "business",
        "unknown",
        "advertising",
    ]
    pause_until: int = Field(0, ge=0)
    summary: str = Field("", max_length=320)


_locks = WeakValueDictionary()


def loop_lock():
    # Dramatiq uses asyncio.run for each job. Do not keep a closed loop alive.
    return _locks.setdefault(asyncio.get_running_loop(), asyncio.Lock())


nim = ai.Nim(ai.cfg)
pilot_auto_contact = None
pilot_chat_contact = None


@asynccontextmanager
async def gate():
    # The separate transaction holds the advisory lock across durable commits.
    async with loop_lock():
        if db.engine.dialect.name == "postgresql":
            async with db.engine.begin() as guard:
                await guard.execute(text("SELECT pg_advisory_xact_lock(74295132)"))
                yield
        else:
            yield


async def record(c, action):
    await c.execute(
        db.audit.insert().values(id=uuid.uuid4().hex, created=db.now(), action=action)
    )


async def rules(c):
    return Rules(
        **(
            await c.scalar(
                db.users.select()
                .with_only_columns(db.users.c.settings)
                .where(db.users.c.id == "owner")
            )
            or {"stop": True}
        )
    )


async def allowed(c, key, sent_at=None):
    r = await rules(c)
    p = await c.scalar(
        db.contacts.select()
        .with_only_columns(db.contacts.c.policy)
        .where(db.contacts.c.id == key)
    )
    local = datetime.now(ZoneInfo(r.timezone))
    if (
        r.stop
        or r.vacation
        or key.split(":")[0] not in r.platforms
        or (not r.weekends and local.weekday() > 4)
    ):
        return
    if not r.start <= local.hour < r.end:
        return
    if key.startswith("instagram:") and (
        not p
        or (
            p.get("mode") != "DRAFT_ONLY"
            and not (key == pilot_auto_contact and p.get("mode") == "AUTO_REPLY")
        )
        or (sent_at is not None and not 0 <= time.time() - sent_at < 86400)
    ):
        return
    if key.startswith("instagram:") and ai.cfg.instagram_receive_only:
        binding = await c.scalar(
            db.connections.select()
            .with_only_columns(db.connections.c.rights)
            .where(db.connections.c.id == "instagram")
        )
        if binding != {
            "account": ai.cfg.instagram_account,
            "app": ai.cfg.instagram_app_id,
        }:
            return
    if p is None and not r.unknown:
        return
    contact = Contact(**p) if p else Contact(mode="DRAFT_ONLY")
    if (
        contact.excluded
        or contact.takeover
        or contact.mode in ("DISABLED", "PAUSED")
        or local.timestamp() < contact.pause_until
    ):
        return
    if key.startswith("business:"):
        if isinstance(telegram.bot, telegram.ConnectedBot) and (
            key != f"business:{telegram.bot.chat_id}"
            or r.unknown
            or contact.mode != "DRAFT_ONLY"
            or r.platforms != ["business"]
        ):
            return
        rights = await c.scalar(
            db.connections.select()
            .with_only_columns(db.connections.c.rights)
            .where(db.connections.c.id == "business")
        )
        if (
            not rights
            or not rights["reply"]
            or rights["connection"] != ai.cfg.telegram_business_id
        ):
            return
        if sent_at is not None and not 0 <= time.time() - sent_at < 86400:
            return
        if (
            isinstance(telegram.bot, telegram.ConnectedBot)
            or time.time() - rights.get("checked", 0) >= 300
        ):
            granted = await telegram.bot.refresh(rights["connection"])
            rights.update(reply=granted, checked=time.time())
            await c.execute(
                db.connections.update()
                .where(db.connections.c.id == "business")
                .values(rights=rights)
            )
            await record(
                c, "business refreshed" if granted else "business refresh denied"
            )
            if not granted:
                return
    return contact, r


def tombstone(key, source):
    return "deleted:" + hashlib.sha256(f"{key}|{source}".encode()).hexdigest()


async def accept(m: Incoming):
    key = m.contact
    identity = (
        "message:" + str(m.source_id)
        if key.startswith(("telegram:", "business:")) and m.source_id
        else m.event
    )
    eid = hashlib.sha256((key + "|" + identity).encode()).hexdigest()
    async with gate(), db.engine.begin() as c:
        if not await allowed(c, key, m.sent_at):
            return None, "blocked"
        if await c.scalar(
            db.events.select()
            .with_only_columns(db.events.c.id)
            .where(db.events.c.id == eid)
        ):
            return None, "duplicate"
        if m.source_id and await c.scalar(
            db.connections.select().where(
                db.connections.c.id == tombstone(key, m.source_id)
            )
        ):
            return None, "blocked"
        count = await c.scalar(
            db.events.select()
            .with_only_columns(func.count(db.events.c.id))
            .where(
                db.events.c.state.in_(
                    ["draft", "received", "queued", "awaiting_review"]
                )
            )
        )
        if count >= ai.cfg.queue_limit:
            raise HTTPException(503, "Queue at capacity", headers={"Retry-After": "60"})
        await c.execute(
            db.events.insert().values(
                id=eid,
                contact=key,
                created=db.now(),
                state="awaiting_review"
                if key.startswith("business:")
                and isinstance(telegram.bot, telegram.ConnectedBot)
                else "received",
                body={"text": m.text, "sent_at": m.sent_at, "source_id": m.source_id},
            )
        )
    return eid, "received"


async def process(m: Incoming):
    eid, status = await accept(m)
    return await resume(eid) if eid else status


async def recover():
    async with db.engine.connect() as c:
        ids = list(
            (
                await c.execute(
                    db.events.select()
                    .with_only_columns(db.events.c.id)
                    .where(db.events.c.state == "received")
                    .order_by(db.events.c.created)
                    .limit(50)
                )
            ).scalars()
        )
    for eid in ids:
        await resume(eid)


async def resume(eid, *, review=False):
    async with gate():
        async with db.engine.begin() as c:
            row = (
                await c.execute(
                    db.events.select().where(
                        db.events.c.id == eid,
                        db.events.c.state
                        == ("awaiting_review" if review else "received"),
                    )
                )
            ).first()
            if not row:
                return "duplicate"
            key = row.contact
            m = Incoming(event=eid, contact=key, **row.body)
            choice = await allowed(c, key, m.sent_at)
            if not choice:
                await c.execute(
                    db.events.update()
                    .where(db.events.c.id == eid)
                    .values(state="cancelled", body={})
                )
                return "blocked"
            p, r = choice
            kind = ai.classify(m.text)
            state = "draft"
            if kind == "suspicious":
                state = "flag"
            elif kind not in p.topics or (kind == "advertising" and not r.reject_ads):
                state = "ignore"
            history = []
            extra = {}
            if key.startswith("instagram:"):
                extra = dict(
                    channel="instagram",
                    profile=dict(
                        assistant=ai.cfg.instagram_assistant,
                        owner=ai.cfg.instagram_owner or "the account owner",
                        facts=[],
                        github="",
                    ),
                    unanswered=[],
                )
                if r.memory and state == "draft":
                    q = (
                        db.events.select()
                        .where(
                            db.events.c.contact == key,
                            db.events.c.created < row.created,
                            db.events.c.state.in_(["draft", "approved", "received"]),
                        )
                        .order_by(db.events.c.created.desc())
                        .limit(6)
                    )
                    previous = (await c.execute(q)).all()
                    sent = (
                        await c.execute(
                            db.events.select()
                            .where(
                                db.events.c.contact == key,
                                db.events.c.created < row.created,
                                db.events.c.state == "sent",
                            )
                            .order_by(db.events.c.created.desc())
                            .limit(3)
                        )
                    ).all()
                    history = [
                        {
                            "incoming": x.body["text"][:160],
                            "sent": x.body["reply"][:160],
                        }
                        for x in reversed(sent)
                        if x.body.get("text") and x.body.get("reply")
                    ]
                    extra["unanswered"] = [
                        prev.body["text"][:240]
                        for prev in reversed(previous)
                        if prev.body.get("text")
                    ]
            elif r.memory and state == "draft":
                q = (
                    db.events.select()
                    .where(db.events.c.contact == key, db.events.c.state == "approved")
                    .order_by(db.events.c.created.desc())
                    .limit(3)
                )
                history = [
                    row.body.get("reply", "")[:120] for row in await c.execute(q)
                ]
        body = {
            "source_id": m.source_id,
            "sent_at": m.sent_at,
            "intent": kind,
            "text": m.text[:800],
        }
        if key.startswith("instagram:") and state == "draft":
            from .ig_delivery import owner_request

            if owner_request(m.text):
                body["owner_request"] = True
            elif (
                key == pilot_chat_contact
                and p.mode == "AUTO_REPLY"
                and ai.cfg.llm_provider == "nim"
            ):
                from .ig_chat import social

                if social(m.text):
                    extra["ig_chat"] = True
                    body["ig_chat"] = True
                    # Keep personal summaries and unrelated DM context out of autonomous turns.
                    extra["unanswered"] = []
                    history = (
                        [
                            {
                                "incoming": x.body["text"][:160],
                                "sent": x.body["reply"][:160],
                            }
                            for x in reversed(sent)
                            if x.body.get("automatic")
                            and x.body.get("ig_chat")
                            and x.body.get("reply")
                            and social(x.body.get("text", ""))
                        ]
                        if r.memory
                        else []
                    )
        if state == "draft":
            try:
                if ai.cfg.llm_provider == "mock":
                    out = ai.mock(m.text, kind)
                else:
                    day = db.today()

                    async def reserve():
                        nonlocal day
                        day = db.today()
                        return await db.count(day, ai.cfg.nvidia_daily_request_limit)

                    checkin = bool(extra) and ig_telugu.checkin(m.text)
                    if checkin or (
                        extra.get("ig_chat")
                        and ig_telugu.GREETING.fullmatch(m.text.strip())
                    ):
                        history = []
                        extra["unanswered"] = []
                    elif extra and not extra.get("ig_chat"):
                        extra["profile"]["facts"] = await knowledge.lookup(
                            key.split(":", 1)[1],
                            dict(message=m.text, **extra),
                            instagram=True,
                        )
                    payload = dict(
                        message=m.text,
                        style="Friendly" if checkin else p.personality,
                        summary=p.summary
                        if r.memory and not extra.get("ig_chat") and not checkin
                        else "",
                        history=history,
                        **extra,
                    )
                    out, tokens = await nim.infer(payload, reserve)
                    await db.count(day, 200, tokens)
                    if (
                        checkin
                        and out.suggested_action == "draft"
                        and out.intent == "unknown"
                        and out.risk_level == "low"
                        and not ig_telugu.relevant(out.reply, out.language)
                    ):
                        # Never feed the unrelated draft back into the conversation.
                        approval = out.requires_approval
                        out, tokens = await nim.infer(
                            dict(payload, retry_checkin=True), reserve
                        )
                        await db.count(day, 200, tokens)
                        if approval:
                            out = out.model_copy(update={"requires_approval": True})
                body.update(out.model_dump())
                if (
                    out.intent not in p.topics
                    or out.intent in ("spam", "suspicious")
                    or out.risk_level != "low"
                    or ai.classify(out.reply) in ("spam", "suspicious")
                    or re.search(r"\bI accept\b|\bI agree\b", out.reply, re.I)
                    or not out.reply.strip()
                ):
                    state = "flag"
                elif out.intent == "advertising" and not r.reject_ads:
                    state = "ignore"
                else:
                    state = out.suggested_action
            except ai.Unavailable as exc:
                if key.startswith("instagram:"):
                    print("Instagram inference error", exc.code, flush=True)
                state = "error"
        if (
            state == "draft"
            and key.startswith("instagram:")
            and ig_telugu.checkin(m.text)
            and not ig_telugu.relevant(out.reply, out.language)
        ):
            state = "flag"
            body["review_reason"] = "Telugu check-in needs a direct answer"
        if state == "flag" and key.startswith("instagram:"):
            print(
                "Instagram flagged",
                body.get("review_reason", "Check allowed topic, risk and model action"),
                flush=True,
            )
        if state != "draft":
            body.pop("reply", None)
        async with db.engine.begin() as c:
            if not await allowed(c, key, m.sent_at):
                state, body = "cancelled", {}
            await c.execute(
                db.events.update()
                .where(
                    db.events.c.id == eid,
                    db.events.c.state == ("awaiting_review" if review else "received"),
                )
                .values(state=state, body=body)
            )
            await record(c, state)
        return state
