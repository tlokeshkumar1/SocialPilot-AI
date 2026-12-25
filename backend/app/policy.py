import asyncio
import hashlib
import re
import uuid
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import ai, db
from .providers import Incoming


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Rules(Strict):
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


lock = asyncio.Lock()
nim = ai.Nim(ai.cfg)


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


async def allowed(c, key):
    if key.startswith("business:"):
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
    return contact, r


async def process(m: Incoming):
    # One owner and one ASGI process. Serialize policy edits with inference.
    key = m.contact
    eid = hashlib.sha256((key + "|" + m.event).encode()).hexdigest()
    async with lock:
        async with db.engine.begin() as c:
            choice = await allowed(c, key)
            if not choice:
                return "blocked"
            if await c.scalar(
                db.events.select()
                .with_only_columns(db.events.c.id)
                .where(db.events.c.id == eid)
            ):
                return "duplicate"
            p, r = choice
            kind = ai.classify(m.text)
            state = "draft"
            if kind == "suspicious":
                state = "flag"
            elif kind not in p.topics or (kind == "advertising" and not r.reject_ads):
                state = "ignore"
            history = []
            if r.memory and state == "draft":
                q = (
                    db.events.select()
                    .where(db.events.c.contact == key, db.events.c.state == "approved")
                    .order_by(db.events.c.created.desc())
                    .limit(3)
                )
                history = [
                    row.body.get("reply", "")[:120] for row in await c.execute(q)
                ]
        body = {"intent": kind, "text": m.text[:800]}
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

                    out, tokens = await nim.infer(
                        dict(
                            message=m.text,
                            style=p.personality,
                            summary=p.summary if r.memory else "",
                            history=history,
                        ),
                        reserve,
                    )
                    await db.count(day, 200, tokens)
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
            except ai.Unavailable:
                state = "error"
        if state != "draft":
            body.pop("reply", None)
        async with db.engine.begin() as c:
            if not await allowed(c, key):
                return "blocked"
            await c.execute(
                db.events.insert().values(
                    id=eid, contact=key, created=db.now(), state=state, body=body
                )
            )
            await record(c, state)
        return state
