"""Run from backend. Single paired sender, opt-in delivery."""

import argparse
import asyncio
import getpass
import os
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import uvicorn
from fastapi import HTTPException
from fastapi.staticfiles import StaticFiles

from instagram_link import ACCOUNT, ORIGIN, PATH, proof


class Session:
    def __init__(self):
        self.code = "PAIR " + secrets.token_hex(6)
        self.started = time.time()
        self.sender = None
        self.delivery = None
        self.remember = False

    async def bind(self, contact):
        from app import db, policy

        if self.remember:
            async with policy.gate(), db.engine.begin() as c:
                await c.execute(
                    db.connections.delete().where(
                        db.connections.c.id == "ig_saved_pair"
                    )
                )
                await c.execute(
                    db.connections.insert().values(
                        id="ig_saved_pair",
                        rights={"account": ACCOUNT, "sender": contact},
                    )
                )
        self.sender = contact
        if self.delivery:
            self.delivery.sender = contact
            if self.delivery.auto:
                policy.pilot_auto_contact = contact
            if getattr(self.delivery, "chat", False):
                policy.pilot_chat_contact = contact

    async def restore(self):
        import re

        from app import db

        async with db.engine.begin() as c:
            row = (
                await c.execute(
                    db.connections.select().where(
                        db.connections.c.id == "ig_saved_pair"
                    )
                )
            ).first()
            if (
                not row
                or row.rights.get("account") != ACCOUNT
                or not re.fullmatch(
                    "instagram:[0-9]{1,80}", row.rights.get("sender", "")
                )
            ):
                raise SystemExit("No saved pairing. Restart with --remember-pair.")
            key = row.rights["sender"]
            contact = (
                await c.execute(db.contacts.select().where(db.contacts.c.id == key))
            ).first()
            if (
                not contact
                or contact.policy.get("excluded")
                or contact.policy.get("takeover")
                or contact.policy.get("mode") not in ("DRAFT_ONLY", "AUTO_REPLY")
            ):
                raise SystemExit(
                    "Saved contact is not enabled. Review your contact policy in a manual session."
                )
        await self.bind(key)
        print("Restored tester", key, flush=True)

    async def pause_owner(self):
        from app import db, main, policy

        self.delivery.stopped = True
        self.delivery.takeover = True
        print(
            "Owner activity detected. Sending disarmed. Review contact takeover before restarting.",
            flush=True,
        )
        async with policy.gate(), db.engine.begin() as c:
            row = (
                await c.execute(
                    db.contacts.select().where(db.contacts.c.id == self.sender)
                )
            ).first()
            if row:
                data = dict(
                    row.policy,
                    takeover=True,
                    revision=row.policy.get("revision", 0) + 1,
                )
                await c.execute(
                    db.contacts.update()
                    .where(db.contacts.c.id == self.sender)
                    .values(policy=data)
                )
            await main.cancel(c, self.sender)
            await policy.record(c, "Instagram owner takeover")

    async def consume(self, response, queue=None):
        from app import providers

        echoes = []
        messages = providers.parse(
            "instagram", response.content, response.headers, owner_events=echoes
        )
        if self.delivery and self.sender:
            for recipient, event, stamp in echoes:
                mid = event.get("mid")
                if self.sender == "instagram:" + str(
                    recipient
                ) and not await self.delivery.own_echo(
                    mid, recipient=recipient, event=event, stamp=stamp
                ):
                    print(
                        "Unmatched outgoing event."
                        if mid
                        else "Outgoing event missing ID.",
                        flush=True,
                    )
                    await self.pause_owner()
                    return
        for msg in messages:
            if not 0 <= time.time() - msg.sent_at < 300:
                continue
            if msg.text == self.code:
                if (
                    not self.sender
                    and self.started - 2 <= msg.sent_at <= self.started + 300
                ):
                    await self.bind(msg.contact)
                    print(
                        "Paired. Save this contact in DRAFT_ONLY mode:",
                        self.sender,
                        flush=True,
                    )
                continue
            if msg.contact != self.sender or msg.text.upper().startswith("PAIR "):
                continue
            if queue is None:
                await self.process(msg)
            elif queue.full():
                print("Local queue full. Message skipped.", flush=True)
            else:
                queue.put_nowait(msg)

    async def process(self, msg):
        from app import policy

        if not 0 <= time.time() - msg.sent_at < 300:
            return
        state = await (
            self.delivery.process(msg) if self.delivery else policy.process(msg)
        )
        print("Instagram decision", state, flush=True)

    async def run(self, secret):
        queue = asyncio.Queue(maxsize=16)

        async def worker():
            while True:
                msg = await queue.get()
                try:
                    await self.process(msg)
                except (
                    HTTPException,
                    httpx.HTTPError,
                    ValueError,
                    KeyError,
                    TypeError,
                    AttributeError,
                ):
                    print("Instagram processing rejected. No replay.", flush=True)
                finally:
                    queue.task_done()
                    del msg

        async with asyncio.TaskGroup() as tasks:
            job = tasks.create_task(worker())
            try:
                await self.listen(secret, queue)
            finally:
                job.cancel()

    async def listen(self, secret, queue):
        async with httpx.AsyncClient(
            base_url=ORIGIN, timeout=35, trust_env=False
        ) as client:
            while True:
                if not self.sender and time.time() - self.started > 300:
                    print("Pairing expired. Restart the pilot.")
                    return
                try:
                    r = await client.post(
                        PATH, headers={"X-Pilot-Proof": proof(secret)}
                    )
                    if r.status_code == 204:
                        continue
                    if r.status_code != 200:
                        print(
                            "Listener HTTP",
                            r.status_code,
                            "Check secret, clock and other sessions.",
                        )
                        await asyncio.sleep(10)
                        continue
                    await self.consume(r, queue)
                    del r
                except (
                    httpx.HTTPError,
                    HTTPException,
                    ValueError,
                    KeyError,
                    TypeError,
                    AttributeError,
                ):
                    print("Delivery unavailable or rejected. Retrying.", flush=True)
                    await asyncio.sleep(3)


def check_account(token, facebook=True, transport=None):
    host = "graph.facebook.com" if facebook else "graph.instagram.com"
    if not token or not token.isascii() or not token.isprintable() or " " in token:
        raise SystemExit("Paste only the raw messaging access token.")
    print("Checking account access on", host)
    try:
        with httpx.Client(
            transport=transport, trust_env=False, timeout=15, follow_redirects=False
        ) as client:
            r = client.get(
                f"https://{host}/v27.0/{ACCOUNT}",
                params={"fields": "id"},
                headers={"Authorization": "Bearer " + token},
            )
            data = r.json()
            if (
                r.status_code == 200
                and not data.get("error")
                and str(data.get("id")) == ACCOUNT
            ):
                print("Account access OK. Sending permission remains untested.")
                return
            error = data.get("error") or {}
            code = error.get("code")
            sub = error.get("error_subcode")
            print(
                "HTTP",
                r.status_code,
                "Meta code",
                code if type(code) is int else "unknown",
                "subcode",
                sub if type(sub) is int else "unknown",
            )
    except (httpx.HTTPError, ValueError, AttributeError):
        raise SystemExit("Account check unavailable. No send attempted.") from None
    raise SystemExit(
        "Account access unverified. Check the token, host and account grants. No send attempted."
    )


def main():
    args = argparse.ArgumentParser()
    args.add_argument(
        "--nim",
        action="store_true",
        help="Allow eligible messages to reach configured NVIDIA NIM",
    )
    args.add_argument(
        "--allow-send",
        action="store_true",
        help="Enable explicit owner-approved Instagram sends",
    )
    args.add_argument(
        "--auto-greetings",
        action="store_true",
        help="Permit exact greetings for paired AUTO_REPLY contact",
    )
    args.add_argument(
        "--auto-chat",
        action="store_true",
        help="Low-risk AI social chat for the paired AUTO_REPLY contact only",
    )
    pair = args.add_mutually_exclusive_group()
    pair.add_argument(
        "--remember-pair",
        action="store_true",
        help="Remember the next paired tester locally",
    )
    pair.add_argument(
        "--resume-pair",
        action="store_true",
        help="Reuse a previously paired enabled tester",
    )
    hosts = args.add_mutually_exclusive_group()
    hosts.add_argument(
        "--facebook-graph",
        dest="facebook_graph",
        action="store_true",
        help="Unified Login (default)",
    )
    hosts.add_argument(
        "--instagram-graph",
        dest="facebook_graph",
        action="store_false",
        help="Legacy Instagram Login",
    )
    args.set_defaults(facebook_graph=True)
    args.add_argument(
        "--check-token",
        action="store_true",
        help="Read-only Creator account check and exit",
    )
    args.add_argument(
        "--chat-pace",
        action="store_true",
        help="Paired auto-chat only, 3s cooldown and 30 attempts/hour",
    )
    options = args.parse_args()
    if options.chat_pace and not options.auto_chat:
        args.error("--chat-pace requires --auto-chat")
    if options.auto_chat and (options.auto_greetings or not options.allow_send):
        args.error(
            "--auto-chat requires --allow-send and cannot be combined with --auto-greetings"
        )
    if options.check_token:
        if options.allow_send or options.auto_greetings:
            args.error("Run --check-token separately")
        check_account(
            getpass.getpass("Instagram messaging access token (hidden): ").strip(),
            options.facebook_graph,
        )
        return
    live = options.nim
    if options.auto_greetings and not options.allow_send:
        args.error("Auto greetings require --allow-send")
    if options.allow_send and not live:
        args.error("Live pilot requires --nim")
    root = Path(__file__).resolve().parent
    dist = root.parent / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        raise SystemExit("Run npm run build in frontend first.")
    if os.getenv("PILOT_VAULT"):
        raise SystemExit("Use a separate terminal without the Telegram vault.")
    folder = Path.home() / ".socialpilot-instagram"
    folder.mkdir(mode=0o700, exist_ok=True)
    os.environ.update(
        DATABASE_URL="sqlite+aiosqlite:///" + (folder / "pilot.db").as_posix(),
        INSTAGRAM_ACCOUNT=ACCOUNT,
        INSTAGRAM_RECEIVE_ONLY="false",
        LLM_PROVIDER="nim" if live else "mock",
        AUTOMATION_ENABLED="false",
        DRY_RUN="true",
    )
    if live:
        from dotenv import dotenv_values

        values = {**dotenv_values(".env"), **dotenv_values("../.env"), **os.environ}
        if not values.get("NVIDIA_API_KEY"):
            os.environ["NVIDIA_API_KEY"] = getpass.getpass("NVIDIA API key (hidden): ")
    from sqlalchemy import select

    from app import ai, db
    from app import main as backend

    secret = getpass.getpass("Meta App Secret (hidden): ")
    if not secret.strip():
        raise SystemExit("Missing secret")
    ai.cfg.instagram_secret = ai.SecretStr(secret)
    ai.cfg.instagram_owner = ai.cfg.instagram_owner or "Lokesh"
    app = backend.app
    app.state.instagram_bridge = True
    if options.allow_send:
        from app.ig_delivery import Delivery

        token = getpass.getpass("Instagram messaging access token (hidden): ").strip()
        if (
            not token
            or token == secret
            or token == ai.cfg.nvidia_api_key.get_secret_value()
        ):
            raise SystemExit("Use a separate Instagram messaging access token")
        check_account(token, options.facebook_graph)
        app.state.ig_delivery = Delivery(
            token,
            options.auto_greetings,
            options.facebook_graph,
            chat=options.auto_chat,
            chat_pace=options.chat_pace,
        )
        print("LIVE Instagram. Emergency stop disarms sending until restart.")
        if options.auto_chat:
            print(
                "LIVE AI chat enabled for paired AUTO_REPLY tester. Use emergency stop before taking over."
            )
        if options.auto_greetings:
            print(
                "AUTO_REPLY can send AI assistant · Hello! without review after pairing."
            )
    original = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(app):
        async with original(app):
            async with db.engine.connect() as c:
                exists = await c.scalar(select(db.users.c.id))
            if not exists:
                await backend.setup(
                    getpass.getpass("Set a local dashboard password (12+ characters): ")
                )
            await backend.expire()
            session = Session()
            session.delivery = getattr(app.state, "ig_delivery", None)
            session.remember = options.remember_pair
            print("Open http://127.0.0.1:18947 and sign in.")
            if options.resume_pair:
                await session.restore()
            else:
                print(
                    "Within five minutes send this from your consenting tester:",
                    session.code,
                    flush=True,
                )
            print(
                "Provider",
                ai.cfg.llm_provider,
                "Ctrl+C stops intake.",
            )
            task = asyncio.create_task(session.run(secret))
            try:
                yield
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    app.router.lifespan_context = lifespan
    app.mount("/", StaticFiles(directory=dist, html=True))
    uvicorn.run(app, host="127.0.0.1", port=18947, access_log=False)


if __name__ == "__main__":
    main()
