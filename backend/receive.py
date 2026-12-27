"""Dedicated local dashboard. The normal application and its outbound routes are never mounted."""

import argparse
import asyncio
import getpass
import hmac
import logging
import secrets
import sys
import time
import warnings
from collections import deque
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import uvicorn
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.polling import Halt, Receiver


class Password(BaseModel):
    password: SecretStr


def dashboard(receiver, password):
    session = secrets.token_urlsafe(40)
    attempts = deque()
    logged_in = False

    @asynccontextmanager
    async def lifespan(app):
        yield
        receiver.stop()
        if receiver.task:
            with suppress(asyncio.CancelledError):
                await receiver.task

    app = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    def owner(auth=Depends(HTTPBearer())):
        if not logged_in or not hmac.compare_digest(
            session.encode(), auth.credentials.encode()
        ):
            raise HTTPException(401)

    @app.post("/api/v1/auth/login")
    async def login(data: Password):
        nonlocal logged_in
        while attempts and time.monotonic() - attempts[0] > 60:
            attempts.popleft()
        if len(attempts) >= 6:
            raise HTTPException(429)
        attempts.append(time.monotonic())
        if not hmac.compare_digest(
            data.password.get_secret_value().encode(), password.encode()
        ):
            raise HTTPException(401)
        logged_in = True
        if hasattr(receiver, 'run') and receiver.task is None and not receiver.stopped:
            receiver.task = asyncio.create_task(receiver.run())
        return {"access": session, "refresh": ""}

    @app.post("/api/v1/auth/logout", dependencies=[Depends(owner)])
    async def logout():
        nonlocal logged_in
        receiver.stop()
        logged_in = False

    @app.post("/api/v1/automation/emergency-stop", dependencies=[Depends(owner)])
    async def stop():
        receiver.stop()

    if hasattr(receiver, "routes"):
        receiver.routes(app, owner)

    @app.get("/api/v1/dashboard", dependencies=[Depends(owner)])
    async def inbox():
        if hasattr(receiver,"snapshot"):
            return await receiver.snapshot()
        return dict(
            receiver=receiver.status,
            controlled=receiver.view() if hasattr(receiver, "view") else None,
            demo=hasattr(receiver, "view"),
            challenge=receiver.challenge
            if receiver.status.startswith("Ready")
            else None,
            rules={"stop": receiver.stopped, "timezone": "Asia/Kolkata"},
            events=[receiver.message] if receiver.message else [],
            contacts=[],
            usage=[],
            provider="mock",
            automation=False,
            dry_run=True,
        )

    if not (Path(__file__).resolve().parents[1] / "frontend/dist/index.html").is_file():
        return app
    app.mount(
        "/",
        StaticFiles(
            directory=Path(__file__).resolve().parents[1] / "frontend/dist",
            html=True,
            check_dir=False,
        ),
    )
    return app


def hidden(label):
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        return getpass.getpass(label).strip()


def start():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--allow-one-reply", action="store_true")
    args = parser.parse_args()
    if args.allow_one_reply and not args.draft:
        parser.error("Requires --draft")
    if not args.live:
        print("Offline only. No token requested or polling started.")
        return
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise Halt("Use a private terminal.")
    print(
        "Dedicated bot only. Polling confirms queued updates and sets allowed update types. No sending."
    )
    phrase = "APPROVE TEST POLLING" if args.draft else "APPROVE RECEIVE ONLY"
    if input(f"Type {phrase} to continue: ") != phrase:
        return
    if not (Path(__file__).resolve().parents[1] / "frontend/dist/index.html").exists():
        raise Halt("Build frontend first.")
    owner = int(hidden("Your numeric Telegram user ID: "))
    sender = int(hidden("Consenting sender numeric Telegram user ID: "))
    password = hidden("New temporary dashboard password (12+ characters): ")
    if not 12 <= len(password) <= 128:
        raise Halt("Invalid password length.")
    token = hidden("Bot token (hidden): ")
    if args.draft:
        from app.controlled import Controlled

        if (
            args.allow_one_reply
            and input(
                "Type ENABLE MANUAL SEND to unlock separate dashboard confirmation: "
            )
            != "ENABLE MANUAL SEND"
        ):
            return
        receiver = Controlled(
            token,
            owner,
            sender,
            hidden("New dedicated NVIDIA key (hidden): "),
            enable_send=args.allow_one_reply,
        )
    else:
        receiver = Receiver(token, owner, sender)
    logging.disable(logging.CRITICAL)
    print(
        "Open http://127.0.0.1:18946 and sign in. Polling starts on login. Ctrl+C closes the dashboard."
    )
    uvicorn.run(
        dashboard(receiver, password),
        host="127.0.0.1",
        port=18946,
        access_log=False,
        log_config=None,
        proxy_headers=False,
    )


if __name__ == "__main__":
    try:
        start()
    except Halt as exc:
        raise SystemExit(str(exc)) from None
    except (Exception, KeyboardInterrupt):
        raise SystemExit(
            "Receiver closed. Check local inputs and frontend build."
        ) from None
