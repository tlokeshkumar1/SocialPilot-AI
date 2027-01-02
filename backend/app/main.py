import asyncio
import collections
import hashlib
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Literal
from urllib.parse import urlencode, urlsplit

import jwt
from argon2 import PasswordHasher
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.security import HTTPBearer
from pydantic import Field, SecretStr
from sqlalchemy import func

from . import ai, db, providers, telegram
from . import instagram as ig
from . import policy as p


@asynccontextmanager
async def lifespan(app):
    if db.engine.dialect.name == "sqlite":
        async with db.engine.begin() as c:
            await c.run_sync(db.meta.create_all)
    if ai.cfg.llm_provider == "mock":
        await drain()
    yield
    await db.engine.dispose()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
prefix = "/api/v1"
ph = PasswordHasher()
sign = secrets.token_bytes(48)
bearer = HTTPBearer()
attempts = collections.deque()


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Invalid request"}, 422)


@app.middleware("http")
async def headers(req, call):
    if int(req.headers.get("content-length", "0") or 0) > 65536:
        return JSONResponse({}, 413)
    response = await call(req)
    response.headers["Cache-Control"] = "no-store"
    return response


class Password(p.Strict):
    password: SecretStr = Field(min_length=12, max_length=128)


class Refresh(p.Strict):
    refresh: SecretStr


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def tokens(sid, g):
    refresh = secrets.token_urlsafe(40)
    return {
        "access": jwt.encode(
            dict(sub=sid, g=g, exp=int(time.time()) + 900), sign, algorithm="HS256"
        ),
        "refresh": refresh,
    }


async def validate(token):
    try:
        data = jwt.decode(token, sign, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise HTTPException(401)
    async with db.engine.connect() as c:
        q = db.sessions.select().where(
            db.sessions.c.id == data["sub"],
            db.sessions.c.generation == data["g"],
            db.sessions.c.expires > int(time.time()),
        )
        if not await c.scalar(q):
            raise HTTPException(401)
    return data["sub"]


async def owner(auth=Depends(bearer)):
    return await validate(auth.credentials)


protected = [Depends(owner)]


async def setup(password):
    Password(password=password)
    async with db.engine.begin() as c:
        if await c.scalar(db.users.select()):
            raise ValueError("Owner already exists")
        await c.execute(
            db.users.insert().values(
                id="owner", password=ph.hash(password), settings=p.Rules().model_dump()
            )
        )


@app.get(prefix + "/system/health")
async def health():
    async with db.engine.connect() as c:
        await c.scalar(db.users.select())
    delivery = getattr(app.state, "ig_delivery", None)
    return {"status": "ok", "dry_run": not (delivery and not delivery.stopped)}


@app.post(prefix + "/auth/login")
async def login(data: Password):
    while attempts and attempts[0] < time.monotonic() - 60:
        attempts.popleft()
    if len(attempts) >= 6:
        raise HTTPException(429)
    attempts.append(time.monotonic())
    async with db.engine.begin() as c:
        hashed = await c.scalar(
            db.users.select().with_only_columns(db.users.c.password)
        )
        try:
            await asyncio.to_thread(ph.verify, hashed, data.password.get_secret_value())
        except Exception:
            raise HTTPException(401) from None
        sid = secrets.token_hex(16)
        t = tokens(sid, 0)
        await c.execute(
            db.sessions.insert().values(
                id=sid,
                refresh=digest(t["refresh"]),
                expires=int(time.time()) + 604800,
                generation=0,
            )
        )
        await p.record(c, "login")
        return t


@app.post(prefix + "/auth/refresh")
async def refresh(data: Refresh):
    async with db.engine.begin() as c:
        q = db.sessions.c.refresh == digest(data.refresh.get_secret_value())
        row = (
            await c.execute(
                db.sessions.select().where(q, db.sessions.c.expires > int(time.time()))
            )
        ).first()
        if not row:
            raise HTTPException(401)
        t = tokens(row.id, row.generation + 1)
        if not (
            await c.execute(
                db.sessions.update()
                .where(q)
                .values(refresh=digest(t["refresh"]), generation=row.generation + 1)
            )
        ).rowcount:
            raise HTTPException(401)
        return t


@app.post(prefix + "/auth/logout")
async def logout(sid=Depends(owner)):
    async with db.engine.begin() as c:
        await c.execute(db.sessions.delete().where(db.sessions.c.id == sid))


@app.get(prefix + "/openapi.json", dependencies=protected)
async def schema():
    return app.openapi()


@app.get(prefix + "/dashboard", dependencies=protected)
async def dashboard():
    async with db.engine.connect() as c:

        async def rows(q):
            return (await c.execute(q)).mappings().all()

        cfg = ai.cfg
        rights = (
            await c.scalar(
                db.connections.select()
                .with_only_columns(db.connections.c.rights)
                .where(db.connections.c.id == "business")
            )
            or {}
        )
        delivery = getattr(app.state, "ig_delivery", None)
        return dict(
            ig_live=delivery.status() if delivery else None,
            instagram_mode="render_bridge"
            if getattr(app.state, "instagram_bridge", False)
            else ig.provider.mode,
            business_status=(
                "offline"
                if not rights
                else "revoked"
                if not rights["reply"]
                else "stale"
                if time.time() - rights.get("checked", 0) >= 300
                else "fixture authorized"
            ),
            rules=await p.rules(c),
            contacts=await rows(db.contacts.select()),
            events=await rows(
                db.events.select().order_by(db.events.c.created.desc()).limit(200)
            ),
            audit=await rows(
                db.audit.select().order_by(db.audit.c.created.desc()).limit(100)
            ),
            usage=await rows(
                db.usage.select().order_by(db.usage.c.id.desc()).limit(30)
            ),
            today=db.today(),
            model=cfg.nvidia_model,
            provider=cfg.llm_provider,
            limit=cfg.nvidia_daily_request_limit,
            dry_run=not (delivery and not delivery.stopped),
            automation=bool(delivery and delivery.auto and not delivery.stopped),
        )


@app.websocket(prefix + "/updates")
async def updates(ws: WebSocket):
    await ws.accept()
    try:
        token = await asyncio.wait_for(ws.receive_text(), 5)
        last = None
        while True:
            await validate(token)
            async with db.engine.connect() as c:
                current = await c.scalar(
                    db.audit.select().order_by(db.audit.c.created.desc()).limit(1)
                )
            if last != current:
                await ws.send_json({"changed": True})
            last = current
            await asyncio.sleep(5)
    except Exception:
        try:
            await ws.close()
        except RuntimeError:
            pass


async def cancel(c, key=None, business=False, instagram=False):
    q = db.events.update().where(
        db.events.c.state.in_(["received", "draft", "queued", "awaiting_review"])
    )
    if instagram:
        q = q.where(db.events.c.contact.like("instagram:%"))
    if business:
        q = q.where(db.events.c.contact.like("business:%"))
    if key:
        q = q.where(db.events.c.contact == key)
    await c.execute(q.values(state="cancelled", body={}))
    await c.execute(
        db.outbox.update()
        .where(
            db.outbox.c.state == "pending",
            db.outbox.c.event.in_(
                db.events.select()
                .with_only_columns(db.events.c.id)
                .where(db.events.c.state == "cancelled")
            ),
        )
        .values(state="cancelled")
    )


@app.post(prefix + "/rules", dependencies=protected)
async def rules(data: p.Rules):
    async with p.gate(), db.engine.begin() as c:
        current = await p.rules(c)
        if data.revision != current.revision:
            raise HTTPException(409)
        data.revision += 1
        await c.execute(
            db.users.update()
            .where(db.users.c.id == "owner")
            .values(settings=data.model_dump())
        )
        await cancel(c)
        await p.record(c, "stop" if data.stop else "rules updated")


@app.post(prefix + "/automation/emergency-stop", dependencies=protected)
async def stop():
    delivery = getattr(app.state, "ig_delivery", None)
    if delivery:
        delivery.stopped = True
    async with p.gate(), db.engine.begin() as c:
        r = await p.rules(c)
        r.stop = True
        r.revision += 1
        await c.execute(
            db.users.update()
            .where(db.users.c.id == "owner")
            .values(settings=r.model_dump())
        )
        await cancel(c)
        await p.record(c, "stop")


@app.post(prefix + "/contacts/{key}", dependencies=protected)
async def contact(key: str, data: p.Contact):
    try:
        providers.Incoming(event="1", contact=key, text="1")
    except ValueError:
        raise HTTPException(422)
    async with p.gate(), db.engine.begin() as c:
        existing = await c.scalar(
            db.contacts.select()
            .with_only_columns(db.contacts.c.policy)
            .where(db.contacts.c.id == key)
        )
        if (
            existing
            and data.revision != existing.get("revision", 0)
            and not data.excluded
        ):
            raise HTTPException(409)
        data.revision = (existing or {}).get("revision", 0) + 1
        if data.excluded or data.mode == "DISABLED":
            await c.execute(
                db.connections.delete().where(
                    db.connections.c.id == "ig_saved_pair",
                    db.connections.c.rights["sender"].as_string() == key,
                )
            )
            delivery = getattr(app.state, "ig_delivery", None)
            if delivery and delivery.sender == key:
                delivery.stopped = True
                delivery.takeover = True
        if data.excluded:
            data.summary = ""
        await c.execute(db.contacts.delete().where(db.contacts.c.id == key))
        await c.execute(db.contacts.insert().values(id=key, policy=data.model_dump()))
        await cancel(c, key)
        if data.excluded:
            await c.execute(
                db.events.update().where(db.events.c.contact == key).values(body={})
            )
        await p.record(c, "excluded" if data.excluded else "policy updated")


@app.post(prefix + "/simulate", dependencies=protected)
async def simulate(data: providers.Incoming):
    if not data.contact.startswith("demo:") or ai.cfg.llm_provider != "mock":
        raise HTTPException(403)
    return await p.process(data)


class ManualDM(p.Strict):
    message: str = Field(min_length=1, max_length=1400)
    context: str = Field(default="", max_length=500)
    consent: Literal[True]


@app.post(prefix + "/instagram/manual", dependencies=protected)
async def manual_instagram(data: ManualDM):
    async def enabled():
        async with db.engine.connect() as c:
            if (await p.rules(c)).stop:
                raise HTTPException(409, "Emergency stop active")

    await enabled()
    message = data.message.strip()
    kind = ai.classify(message)
    if not message or any(
        ai.classify(item) in {"spam", "suspicious"} for item in (message, data.context)
    ):
        raise HTTPException(422, "Review manually")
    mode = ai.cfg.llm_provider
    if mode == "mock":
        draft = ai.mock(message, kind)
    else:
        day = db.today()

        async def reserve():
            nonlocal day
            await enabled()
            day = db.today()
            return await db.count(day, ai.cfg.nvidia_daily_request_limit)

        try:
            draft, tokens = await p.nim.infer(
                dict(
                    channel="instagram",
                    message=message,
                    profile=dict(
                        assistant=ai.cfg.instagram_assistant,
                        owner=ai.cfg.instagram_owner or "the account owner",
                        facts="",
                        github="",
                    ),
                    history=[],
                    unanswered=[data.context] if data.context else [],
                ),
                reserve,
            )
            await db.count(day, ai.cfg.nvidia_daily_request_limit, tokens)
        except ai.Unavailable:
            raise HTTPException(503, "No draft available") from None
    await enabled()
    if (
        draft.risk_level != "low"
        or draft.suggested_action != "draft"
        or not draft.reply.strip()
        or draft.intent in {"spam", "suspicious"}
        or ai.classify(draft.reply) in {"spam", "suspicious"}
    ):
        raise HTTPException(422, "Review manually")
    return JSONResponse(
        {"mode": mode, "reply": "AI assistant · " + draft.reply},
        headers={"Cache-Control": "no-store"},
    )


class InstagramReply(p.Strict):
    reply: str = Field(min_length=1, max_length=800)


@app.post(prefix + "/instagram/send/{eid}", dependencies=protected)
async def instagram_send(eid: str, data: InstagramReply):
    delivery = getattr(app.state, "ig_delivery", None)
    if not delivery:
        raise HTTPException(409, "Live pilot disabled")
    return {"delivery": await delivery.send(eid, data.reply)}


class Decision(p.Strict):
    action: Literal["approve", "reject", "ignore"]
    reply: str = Field("", max_length=800)


@app.post(prefix + "/approvals/{eid}", dependencies=protected)
async def decide(eid: str, data: Decision):
    async with p.gate(), db.engine.begin() as c:
        row = (
            await c.execute(
                db.events.select().where(
                    db.events.c.id == eid, db.events.c.state == "draft"
                )
            )
        ).first()
        if not row:
            raise HTTPException(409)
        if not await p.allowed(c, row.contact, row.body.get("sent_at", 0)):
            # Commit a failed refresh and invalidate this draft before reporting conflict.
            await c.execute(
                db.events.update()
                .where(db.events.c.id == eid)
                .values(state="cancelled", body={})
            )
            return JSONResponse({"detail": "Permission expired"}, 409)
        body = row.body
        state = "ignore" if data.action == "ignore" else "rejected"
        if data.action == "approve":
            state = "queued"
            if data.reply.strip():
                body["reply"] = data.reply
            await c.execute(
                db.outbox.insert().values(id=eid, event=eid, state="pending")
            )
        await c.execute(
            db.events.update()
            .where(db.events.c.id == eid)
            .values(state=state, body=body)
        )
        await p.record(c, state)
    await drain()


async def expire():
    async with p.gate(), db.engine.begin() as c:
        days = (await p.rules(c)).retention_days
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        ids = (
            db.events.select()
            .with_only_columns(db.events.c.id)
            .where(db.events.c.created < cutoff)
        )
        await c.execute(db.outbox.delete().where(db.outbox.c.event.in_(ids)))
        await c.execute(db.events.delete().where(db.events.c.created < cutoff))
        await c.execute(
            db.connections.delete().where(
                db.connections.c.id.like("oauth:%"),
                db.connections.c.rights["expires"].as_integer() < int(time.time()),
            )
        )


async def drain():
    await expire()
    await p.recover()
    async with db.engine.connect() as c:
        ids = list(
            (
                await c.execute(
                    db.events.select()
                    .with_only_columns(db.events.c.id)
                    .where(db.events.c.state == "queued")
                    .order_by(db.events.c.created)
                    .where(
                        func.coalesce(db.events.c.body["next_attempt"].as_float(), 0)
                        <= time.time()
                    )
                    .limit(100)
                )
            ).scalars()
        )
    for eid in ids:
        async with p.gate():
            async with db.engine.begin() as c:
                row = (
                    await c.execute(
                        db.events.select().where(
                            db.events.c.id == eid, db.events.c.state == "queued"
                        )
                    )
                ).first()
                if not row:
                    continue
                entry = (
                    await c.execute(db.outbox.select().where(db.outbox.c.event == eid))
                ).first()
                if not entry:
                    continue
                body = row.body
                if entry.state == "dispatching":
                    outcome = "uncertain"
                elif entry.state != "pending":
                    continue
                elif not await p.allowed(c, row.contact, body.get("sent_at", 0)):
                    outcome = "cancelled"
                elif row.contact.startswith("instagram:"):
                    # Review only. Never pass Instagram recipients to Telegram.
                    outcome = "simulated"
                elif body.get("next_attempt", 0) > time.time():
                    continue
                else:
                    outcome = "dispatching"
                    body["attempts"] = body.get("attempts", 0) + 1
                    await c.execute(
                        db.outbox.update()
                        .where(db.outbox.c.event == eid)
                        .values(state=outcome)
                    )
            # A crash after this commit is ambiguous. Never replay it automatically.
            if outcome == "dispatching":
                try:
                    outcome, due = await asyncio.wait_for(
                        telegram.bot.send(
                            row.contact, body["reply"], ai.cfg.telegram_business_id
                        ),
                        timeout=3,
                    )
                except TimeoutError:
                    outcome, due = "uncertain", 0
                if outcome == "retry":
                    body["next_attempt"] = due
                    outcome = "pending" if body["attempts"] < 3 else "failed"
            state = {"simulated": "approved", "pending": "queued"}.get(outcome, outcome)
            async with db.engine.begin() as c:
                await c.execute(
                    db.outbox.update()
                    .where(db.outbox.c.event == eid)
                    .values(state=outcome)
                )
                await c.execute(
                    db.events.update()
                    .where(db.events.c.id == eid)
                    .values(state=state, body=body)
                )
                await p.record(c, "dry run" if outcome == "simulated" else outcome)


@app.delete(prefix + "/privacy/history", dependencies=protected)
async def delete():
    async with p.gate(), db.engine.begin() as c:
        await c.execute(db.outbox.delete())
        await c.execute(db.events.delete())
        await p.record(c, "history erased")


@app.get(prefix + "/webhooks/instagram")
async def challenge(request: Request):
    q = request.query_params
    providers.verify(
        ai.cfg.verify_token.get_secret_value(), q.get("hub.verify_token", "")
    )
    if q.get("hub.mode") != "subscribe":
        raise HTTPException(400)
    return PlainTextResponse(q.get("hub.challenge", ""))


@app.post(prefix + "/webhooks/{platform}")
async def webhook(platform: str, request: Request, background: BackgroundTasks):
    try:
        messages = providers.parse(platform, await request.body(), request.headers)
    except (ValueError, KeyError, AttributeError, TypeError):
        raise HTTPException(400) from None
    for m in messages:
        if isinstance(m, providers.Connection):
            async with p.gate(), db.engine.begin() as c:
                prev = await c.scalar(
                    db.connections.select()
                    .with_only_columns(db.connections.c.rights)
                    .where(db.connections.c.id == "business")
                )
                reset = bool(
                    prev
                    and prev["connection"] == m.connection
                    and time.time() - prev.get("last_update", time.time()) >= 604800
                )
                if reset:
                    await cancel(c, business=True)
                    # A gap is not a grant. Require authoritative verification.
                    if m.reply and not await telegram.bot.refresh(m.connection):
                        m.reply = False
                if (
                    not reset
                    and prev
                    and prev["connection"] == m.connection
                    and (
                        prev["update"] > m.update
                        or (
                            prev["update"] == m.update
                            and (m.reply or not prev["reply"])
                        )
                    )
                ):
                    continue
                await c.execute(
                    db.connections.delete().where(db.connections.c.id == "business")
                )
                await c.execute(
                    db.connections.insert().values(
                        id="business",
                        rights={
                            **m.model_dump(),
                            "last_update": time.time(),
                            "checked": 0
                            if prev and not prev["reply"] and m.reply
                            else time.time(),
                        },
                    )
                )
                if not m.reply or (prev and prev["connection"] != m.connection):
                    await cancel(c, business=True)
                await p.record(c, "business permissions updated")
        elif isinstance(m, providers.Withdrawal):
            async with p.gate(), db.engine.begin() as c:
                for source in set(m.ids):
                    key = p.tombstone(m.contact, source)
                    if not await c.scalar(
                        db.connections.select().where(db.connections.c.id == key)
                    ):
                        await c.execute(
                            db.connections.insert().values(
                                id=key, rights={"deleted": True}
                            )
                        )
                ids = (
                    db.events.select()
                    .with_only_columns(db.events.c.id)
                    .where(
                        db.events.c.contact == m.contact,
                        db.events.c.body["source_id"].as_integer().in_(m.ids),
                    )
                )
                await c.execute(
                    db.outbox.update()
                    .where(db.outbox.c.event.in_(ids), db.outbox.c.state == "pending")
                    .values(state="cancelled")
                )
                await c.execute(
                    db.events.update()
                    .where(db.events.c.id.in_(ids))
                    .values(state="withdrawn", body={})
                )
                await p.record(c, "business message withdrawn")
        else:
            eid, _ = await p.accept(m)
            if eid:
                background.add_task(p.resume, eid)
    return {"ok": True}


@app.post(prefix + "/recovery/{eid}/{resolution}", dependencies=protected)
async def resolve(eid: str, resolution: Literal["confirmed", "abandon"]):
    async with p.gate(), db.engine.begin() as c:
        result = await c.execute(
            db.events.update()
            .where(db.events.c.id == eid, db.events.c.state == "uncertain")
            .values(state=resolution)
        )
        if result.rowcount != 1:
            raise HTTPException(409)
        await c.execute(
            db.outbox.update().where(db.outbox.c.event == eid).values(state=resolution)
        )
        await p.record(c, "operator " + resolution + " " + eid[:12])


@app.post(prefix + "/privacy/expire", dependencies=protected)
async def purge():
    await expire()


@app.post(prefix + "/draft/{eid}", dependencies=protected)
async def draft(eid: str):
    if ai.cfg.llm_provider != "mock":
        raise HTTPException(403)
    result = await p.resume(eid, review=True)
    if result in ("blocked", "duplicate"):
        raise HTTPException(409)
    return {"state": result, "mode": "mock"}


@app.post(prefix + "/setup/nvidia", dependencies=protected)
async def check_model():
    return {
        "model": ai.cfg.nvidia_model,
        "configured": bool(ai.cfg.nvidia_api_key.get_secret_value()),
        "test": "local mock",
        "deprecated": ai.cfg.nvidia_model in ai.DEPRECATED,
        "sample": ai.mock("job", "recruitment"),
    }


@app.get(prefix + "/setup/telegram", dependencies=protected)
async def setup_bot():
    return {
        "webhook": prefix + "/webhooks/telegram",
        "secret_present": bool(ai.cfg.telegram_secret.get_secret_value()),
        "connection_selected": bool(ai.cfg.telegram_business_id),
        "allowed_updates": [
            "business_connection",
            "business_message",
            "edited_business_message",
            "deleted_business_messages",
        ],
        "delivery": "offline",
    }


@app.post(prefix + "/setup/instagram")
async def instagram(sid=Depends(owner)):
    cfg = ai.cfg
    uri = urlsplit(cfg.instagram_redirect)
    if (
        not cfg.instagram_app_id.isdecimal()
        or uri.scheme != "https"
        or not uri.hostname
        or uri.fragment
        or uri.username
    ):
        raise HTTPException(409)
    state = secrets.token_urlsafe(32)
    async with db.engine.begin() as c:
        await c.execute(
            db.connections.insert().values(
                id="oauth:" + digest(state),
                rights={"session": sid, "expires": int(time.time()) + 300},
            )
        )
    return {
        "url": "https://www.instagram.com/oauth/authorize?"
        + urlencode(
            dict(
                client_id=cfg.instagram_app_id,
                redirect_uri=cfg.instagram_redirect,
                response_type="code",
                scope="instagram_business_basic,instagram_business_manage_messages",
                state=state,
            )
        )
    }


class TelegramSetup(p.Strict):
    test_chat: str = Field(pattern=r"^[1-9][0-9]{0,15}$")


@app.post(prefix + "/setup/telegram", dependencies=protected)
async def prepare_bot(data: TelegramSetup):
    async with p.gate(), db.engine.begin() as c:
        rules = await p.rules(c)
        if rules.unknown or rules.stop or rules.platforms != ["business"]:
            raise HTTPException(409)
        rows = list(
            await c.execute(
                db.contacts.select().where(db.contacts.c.id.like("business:%"))
            )
        )
        enabled = [
            x.id
            for x in rows
            if not x.policy["excluded"]
            and not x.policy["takeover"]
            and x.policy["mode"] not in ("PAUSED", "DISABLED")
        ]
        if enabled != ["business:" + data.test_chat] or not await p.allowed(
            c, enabled[0]
        ):
            raise HTTPException(409)
        if next(x.policy["mode"] for x in rows if x.id == enabled[0]) != "DRAFT_ONLY":
            raise HTTPException(409)
        await p.record(c, "single business chat preflight")
        return {"scope": "one draft-only chat", "registered": False, "network": False}


class OAuthState(p.Strict):
    state: SecretStr


@app.post(prefix + "/setup/instagram/validate")
async def validate_state(data: OAuthState, sid=Depends(owner)):
    async with db.engine.begin() as c:
        t = db.connections.c
        r = await c.execute(
            db.connections.delete().where(
                t.id == "oauth:" + digest(data.state.get_secret_value()),
                t.rights["session"].as_string() == sid,
                t.rights["expires"].as_integer() > int(time.time()),
            )
        )
        if r.rowcount != 1:
            raise HTTPException(403)
    return {"validated": True, "connected": False}


class Callback(OAuthState):
    code: SecretStr


@app.post(prefix + "/setup/instagram/callback")
async def callback(data: Callback, sid=Depends(owner)):
    await validate_state(data, sid)
    async with p.gate():
        await ig.provider.exchange(data.code.get_secret_value(), ai.cfg)
    return {"mode": ig.provider.mode, "validated": True}


@app.post(prefix + "/setup/instagram/subscribe", dependencies=protected)
async def subscribe_instagram():
    async with p.gate(), db.engine.begin() as c:
        await ig.provider.subscribe(ai.cfg)
        if ig.provider.mode == "receive_only":
            await c.execute(
                db.connections.delete().where(db.connections.c.id == "instagram")
            )
            await c.execute(
                db.connections.insert().values(
                    id="instagram",
                    rights={
                        "account": ai.cfg.instagram_account,
                        "app": ai.cfg.instagram_app_id,
                    },
                )
            )
    return {"mode": ig.provider.mode, "fields": ["messages"], "delivery": "disabled"}


@app.post(prefix + "/setup/instagram/renew", dependencies=protected)
async def renew():
    async with p.gate():
        await ig.provider.renew(ai.cfg)
    return {"mode": ig.provider.mode, "renewed": True}


@app.post(prefix + "/setup/instagram/revoke", dependencies=protected)
async def revoke():
    delivery = getattr(app.state, "ig_delivery", None)
    if delivery:
        delivery.stopped = True
        delivery.takeover = True
    async with p.gate(), db.engine.begin() as c:
        await c.execute(
            db.connections.delete().where(db.connections.c.id == "ig_saved_pair")
        )
        if not getattr(app.state, "instagram_bridge", False):
            await ig.provider.revoke()
        await c.execute(
            db.connections.delete().where(db.connections.c.id == "instagram")
        )
        rules = await p.rules(c)
        rules.platforms = [name for name in rules.platforms if name != "instagram"]
        rules.revision += 1
        await c.execute(
            db.users.update()
            .where(db.users.c.id == "owner")
            .values(settings=rules.model_dump())
        )
        await cancel(c, instagram=True)
        await p.record(c, "Instagram disconnected")
    return {"mode": ig.provider.mode, "connected": False}


if __name__ == "__main__":
    import getpass

    async def init():
        async with lifespan(app):
            await setup(getpass.getpass("New owner password (12+ characters): "))

    asyncio.run(init())
