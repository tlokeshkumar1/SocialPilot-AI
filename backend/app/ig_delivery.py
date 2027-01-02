"""Local pilot only. One attempt per signed inbound event, no implicit retries."""

import asyncio
import hashlib
import re
import time
from collections import deque

import httpx
from fastapi import HTTPException
from sqlalchemy import select

from . import ai, db, policy, secretary

LABEL = "AI assistant · "
GREETING = re.compile(
    r"(?:hi|hello|hey|namaste|good (?:morning|afternoon|evening))[ !.]*", re.I
)


def owner_request(text):
    data = {"message": text, "profile": {"owner": ai.cfg.instagram_owner or "Lokesh"}}
    return (
        re.search(
            r"\b(?:ask|tell|inform|remind|invite)\s+"
            + re.escape(data["profile"]["owner"].split()[0])
            + r"\b",
            text,
            re.I,
        )
        is not None
        or secretary.owner_intent(data)
        in {
            "proposal",
            "attendance",
            "correction",
        }
        or any(
            pattern.search(text.lower())
            for pattern in (
                secretary.PLAN,
                secretary.RELAY,
                secretary.CHOICE,
                secretary.OUTING,
            )
        )
    )


class Delivery:
    def __init__(
        self,
        token,
        auto=False,
        facebook=False,
        transport=None,
        *,
        chat=False,
        chat_pace=False,
    ):
        self.token = token
        self.chat = chat
        self.chat_pace = chat and chat_pace
        self.auto = auto or chat
        self.sent_ids = deque(maxlen=128)
        self.pending_receipt = None
        self.last_confirmed = None
        self.takeover = False
        self.host = "graph.facebook.com" if facebook else "graph.instagram.com"
        self.transport = transport
        self.sender = None
        self.fresh = set()
        self.stopped = False
        self.lock = asyncio.Lock()

    async def own_echo(self, mid, *, recipient=None, event=None, stamp=None):
        if not isinstance(mid, str) or not mid:
            return False
        pending = self.pending_receipt
        if pending is not None and mid not in self.sent_ids:
            await pending.wait()
        receipt = self.last_confirmed
        if mid in self.sent_ids:
            if receipt and mid == receipt[0]:
                self.last_confirmed = None
            return True
        # Only a signed, explicit echo can consume one recent confirmed receipt.
        # Never rely on the public AI label or timing alone.
        if not receipt or not event or event.get("is_echo") is not True:
            print("Echo check: no unused receipt or missing echo marker.", flush=True)
            return False
        _, target, digest, start, end, expires = receipt
        if (
            recipient != target
            or time.monotonic() > expires
            or type(stamp) is not int
            or not start - 2000 <= stamp <= end + 10000
        ):
            print("Echo check: recipient or timestamp mismatch.", flush=True)
            return False
        text = event.get("text")
        if (
            not isinstance(text, str)
            or hashlib.sha256(text.encode()).digest() != digest
            or any(
                event.get(k)
                for k in ("attachments", "is_deleted", "is_unsupported", "is_edited")
            )
        ):
            print("Echo check: content mismatch.", flush=True)
            return False
        self.last_confirmed = None
        self.sent_ids.append(mid)
        print("Instagram echo matched confirmed send with different ID.", flush=True)
        return True

    def status(self):
        return dict(
            active=bool(self.token and not self.stopped),
            auto=self.auto and not self.stopped,
            chat=self.chat and not self.stopped,
            takeover=self.takeover,
            sender=self.sender,
            fresh=sorted(self.fresh) if not self.stopped else [],
        )

    async def process(self, msg):
        if self.takeover or msg.contact != self.sender:
            return "blocked"
        eid, status = await policy.accept(msg)
        if not eid:
            return status
        state = await policy.resume(eid)
        if state != "draft" or self.stopped:
            return state
        self.fresh.add(eid)
        if self.auto and (self.chat or GREETING.fullmatch(msg.text.strip())):
            try:
                return await self.send(eid, "", automatic=True)
            except HTTPException as exc:
                print("Instagram auto withheld:", exc.detail, flush=True)
        return state

    async def send(self, eid, reply, automatic=False):
        async with self.lock:
            async with policy.gate(), db.engine.begin() as c:
                if (
                    self.stopped
                    or not self.token
                    or not self.sender
                    or eid not in self.fresh
                ):
                    raise HTTPException(409, "No active paired draft")
                row = (
                    await c.execute(
                        select(db.events).where(
                            db.events.c.id == eid,
                            db.events.c.contact == self.sender,
                            db.events.c.state == "draft",
                        )
                    )
                ).first()
                if not row:
                    raise HTTPException(409, "Draft no longer available")
                body = dict(row.body)
                stamp = body.get("sent_at", 0)
                permission = await policy.allowed(c, self.sender, stamp)
                if not permission or not 0 <= time.time() - stamp < 86400:
                    raise HTTPException(409, "Permission or reply window expired")
                if automatic:
                    if not (
                        self.auto
                        and permission[0].mode == "AUTO_REPLY"
                        and body.get("risk_level") == "low"
                        and body.get("intent") == "unknown"
                        and (self.chat or GREETING.fullmatch(body["text"].strip()))
                        and time.time() - stamp < 120
                    ):
                        raise HTTPException(
                            409, "Check AUTO_REPLY, topic, risk and message age"
                        )
                    recent = (
                        (
                            await c.execute(
                                select(db.events.c.body).where(
                                    db.events.c.contact == self.sender,
                                    db.events.c.body["ig_attempt"].as_integer()
                                    > int(time.time()) - 3600,
                                )
                            )
                        )
                        .scalars()
                        .all()
                    )
                    cap, gap = (30, 3) if self.chat_pace else (5, 60)
                    if len(recent) >= cap:
                        raise HTTPException(409, f"Hourly attempt limit {cap} reached")
                    if any(time.time() - x["ig_attempt"] < gap for x in recent):
                        raise HTTPException(409, f"Cooldown {gap}s")
                    reply = body["reply"].strip().removeprefix(LABEL)
                    if self.chat:
                        from .ig_chat import eligible

                        if not eligible(body, ai.cfg.instagram_owner):
                            reason = (
                                "Outside social scope"
                                if not body.get("ig_chat")
                                else "Model requested approval"
                                if body.get("requires_approval")
                                else "Confidence below 0.90"
                                if body.get("confidence", 0) < 0.9
                                else "Reply failed local social checks"
                            )
                            raise HTTPException(409, reason)
                    else:
                        if not GREETING.fullmatch(reply):
                            raise HTTPException(409, "Generated reply needs review")
                        reply = "Hello!"
                    body["requires_approval"] = False
                reply = reply.strip().removeprefix(LABEL).strip()
                if (
                    not reply
                    or len(reply) > 800
                    or ai.classify(reply) in {"spam", "suspicious"}
                ):
                    raise HTTPException(422, "Review reply text")
                body.update(
                    reply=LABEL + reply,
                    ig_attempt=int(time.time()),
                    automatic=automatic,
                )
                # Commit before network I/O. A crash remains uncertain and never replays.
                changed = await c.execute(
                    db.events.update()
                    .where(db.events.c.id == eid, db.events.c.state == "draft")
                    .values(state="uncertain", body=body)
                )
                if changed.rowcount != 1:
                    raise HTTPException(409)
                await policy.record(c, "Instagram attempt reserved")
            self.fresh.discard(eid)
            recipient = self.sender.split(":")[1]
            outcome = "cancelled"
            async with policy.gate(), db.engine.begin() as c:
                allowed = await policy.allowed(c, self.sender, stamp)
                if (
                    allowed
                    and (not automatic or allowed[0].mode == "AUTO_REPLY")
                    and not self.stopped
                ):
                    receipt = asyncio.Event()
                    self.pending_receipt = receipt
                    try:
                        outcome = await self.post(recipient, body["reply"])
                    finally:
                        self.pending_receipt = None
                        receipt.set()
                await c.execute(
                    db.events.update()
                    .where(db.events.c.id == eid, db.events.c.state == "uncertain")
                    .values(state=outcome)
                )
                await policy.record(c, "Instagram " + outcome)
            return outcome

    async def post(self, recipient, text):
        from instagram_link import ACCOUNT

        try:
            async with (
                asyncio.timeout(12),
                httpx.AsyncClient(
                    transport=self.transport, trust_env=False, timeout=10
                ) as client,
            ):
                if self.stopped:
                    return "cancelled"
                self.last_confirmed = None
                start = int(time.time() * 1000)
                r = await client.post(
                    f"https://{self.host}/v27.0/{ACCOUNT}/messages",
                    headers={"Authorization": "Bearer " + self.token},
                    json={"recipient": {"id": recipient}, "message": {"text": text}},
                )
                if 400 <= r.status_code < 500 and r.status_code != 408:
                    try:
                        code = r.json().get("error", {}).get("code")
                    except (ValueError, AttributeError):
                        code = None
                    print(
                        "Instagram send rejected",
                        r.status_code,
                        "Meta code",
                        code if type(code) is int else "unknown",
                        flush=True,
                    )
                    if r.status_code in (401, 403, 429) or code in (10, 190, 200):
                        self.stopped = True
                    return "failed"
                data = r.json()
                if (
                    r.status_code == 200
                    and not data.get("error")
                    and isinstance(data.get("message_id"), str)
                    and data["message_id"]
                    and str(data.get("recipient_id")) == recipient
                ):
                    self.sent_ids.append(data["message_id"])
                    self.last_confirmed = (
                        data["message_id"],
                        recipient,
                        hashlib.sha256(text.encode()).digest(),
                        start,
                        int(time.time() * 1000),
                        time.monotonic() + 15,
                    )
                    return "sent"
        except (httpx.HTTPError, ValueError, AttributeError, TimeoutError):
            pass
        return "uncertain"
