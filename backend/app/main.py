import asyncio
import collections
import hashlib
import secrets
import time
from contextlib import asynccontextmanager
from typing import Literal

import jwt
from argon2 import PasswordHasher
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.security import HTTPBearer
from pydantic import Field, SecretStr

from . import ai, db, providers, telegram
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
    return {"status": "ok", "dry_run": True}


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
        return dict(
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
            dry_run=True,
            automation=False,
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


async def cancel(c, key=None, business=False):
    q = db.events.update().where(db.events.c.state.in_(["received", "draft", "queued"]))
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


async def drain():
    await p.recover()
    async with db.engine.connect() as c:
        ids = list(
            (
                await c.execute(
                    db.events.select()
                    .with_only_columns(db.events.c.id)
                    .where(db.events.c.state == "queued")
                    .order_by(db.events.c.created)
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
                outcome, due = await telegram.bot.send(
                    row.contact, body["reply"], ai.cfg.telegram_business_id
                )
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
                if (
                    prev
                    and prev["connection"] == m.connection
                    and prev["update"] >= m.update
                ):
                    continue
                await c.execute(
                    db.connections.delete().where(db.connections.c.id == "business")
                )
                await c.execute(
                    db.connections.insert().values(
                        id="business", rights={**m.model_dump(), "checked": time.time()}
                    )
                )
                if not m.reply or (prev and prev["connection"] != m.connection):
                    await cancel(c, business=True)
                await p.record(c, "business permissions updated")
        elif isinstance(m, providers.Withdrawal):
            async with p.gate(), db.engine.begin() as c:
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


if __name__ == "__main__":
    import getpass

    async def init():
        async with lifespan(app):
            await setup(getpass.getpass("New owner password (12+ characters): "))

    asyncio.run(init())
