"""Run from backend. Single paired sender, local owner review, no Instagram send."""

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

    async def consume(self, response):
        from app import policy, providers

        for msg in providers.parse("instagram", response.content, response.headers):
            if not 0 <= time.time() - msg.sent_at < 300:
                continue
            if msg.text == self.code:
                if (
                    not self.sender
                    and self.started - 2 <= msg.sent_at <= self.started + 300
                ):
                    self.sender = msg.contact
                    print(
                        "Paired. Save this contact in DRAFT_ONLY mode:",
                        self.sender,
                        flush=True,
                    )
                continue
            if msg.contact == self.sender:
                print("Instagram decision", await policy.process(msg), flush=True)

    async def run(self, secret):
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
                    await self.consume(r)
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


def main():
    args = argparse.ArgumentParser()
    args.add_argument(
        "--nim",
        action="store_true",
        help="Allow eligible messages to reach configured NVIDIA NIM",
    )
    live = args.parse_args().nim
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
            print(
                "Open http://127.0.0.1:18947 and sign in. Within five minutes send this from your consenting tester:",
                session.code,
                flush=True,
            )
            print(
                "Provider",
                ai.cfg.llm_provider,
                "Manual review only. Ctrl+C stops intake.",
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
