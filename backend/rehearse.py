"""Disposable loopback-only Telegram rehearsal. No external requests."""

import getpass
import os
import secrets
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import uvicorn
from fastapi.staticfiles import StaticFiles


def start():
    with tempfile.TemporaryDirectory() as directory:
        secret = secrets.token_urlsafe(32)
        os.environ.pop("PILOT_VAULT", None)
        os.environ.update(
            DATABASE_URL="sqlite+aiosqlite:///" + directory + "/sandbox.db",
            LLM_PROVIDER="mock",
            DRY_RUN="true",
            AUTOMATION_ENABLED="false",
            NVIDIA_API_KEY="",
            TELEGRAM_BUSINESS_ID="fixture",
            TELEGRAM_SECRET=secret,
            INSTAGRAM_SECRET="",
            VERIFY_TOKEN="",
        )
        from app import main, policy, telegram

        password = os.environ.pop("REHEARSAL_PASSWORD", None) or getpass.getpass(
            "Temporary owner password (12+ characters): "
        )

        def fixture(req):
            method = req.url.path.rsplit("/", 1)[1]
            if method == "sendMessage":
                print("SIMULATED one approved reply", flush=True)
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "result": {
                        "getMe": {
                            "id": 11,
                            "is_bot": True,
                            "can_connect_to_business": True,
                        },
                        "getBusinessConnection": {
                            "id": "fixture",
                            "user": {"id": 22},
                            "is_enabled": True,
                            "rights": {"can_reply": True},
                        },
                        "sendMessage": {"message_id": 100},
                    }[method],
                },
            )

        telegram.bot = telegram.ConnectedBot(
            fixture,
            token="11:" + secret,
            bot_id=11,
            owner_id=22,
            chat_id=33,
            connection="fixture",
        )

        @asynccontextmanager
        async def lifespan(app):
            async with main.lifespan(app):
                await main.setup(password)
                await main.rules(policy.Rules(platforms=["business"]))
                await main.contact("business:33", policy.Contact(mode="DRAFT_ONLY"))
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://local"
                ) as client:

                    async def deliver(update):
                        response = await client.post(
                            "/api/v1/webhooks/telegram",
                            headers={"x-telegram-bot-api-secret-token": secret},
                            json=update,
                        )
                        response.raise_for_status()

                    await deliver(
                        {
                            "update_id": 1,
                            "business_connection": {
                                "id": "fixture",
                                "is_enabled": True,
                                "rights": {"can_reply": True},
                            },
                        }
                    )
                    for i, chat in enumerate([44, 33, 33], 2):
                        await deliver(
                            {
                                "update_id": i,
                                "business_message": {
                                    "business_connection_id": "fixture",
                                    "message_id": 71,
                                    "date": int(time.time()),
                                    "from": {"id": chat},
                                    "chat": {"type": "private", "id": chat},
                                    "text": "Synthetic test · We are hiring a Python developer. Interested?",
                                },
                            }
                        )
                yield

        main.app.router.lifespan_context = lifespan
        main.app.mount(
            "/",
            StaticFiles(
                directory=Path(__file__).resolve().parents[1] / "frontend/dist",
                html=True,
            ),
        )
        uvicorn.run(main.app, host="127.0.0.1", port=18945, access_log=False)


if __name__ == "__main__":
    start()
