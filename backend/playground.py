"""Private local NVIDIA conversation lab. No Telegram credentials or polling."""

import argparse
import json
import logging
import re
import secrets
import sys
import time
from pathlib import Path
from typing import Literal

import httpx
import uvicorn
from fastapi import Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app import ai, conversation, db
from receive import dashboard, hidden


class Prompt(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=700)
    language: Literal[
        "match", "english", "telugu", "hindi", "hinglish", "romanized_telugu"
    ] = "match"
    instructions: str = Field("", max_length=360)
    previous: str = Field("", max_length=360)


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    ticket: str
    approve: bool


class Lab:
    task = None
    stopped = False
    pending = None
    busy = False

    def __init__(self, key="", transport=None):
        if transport is not None and not isinstance(transport, httpx.MockTransport):
            raise ValueError
        self.live = transport is None and bool(key)
        s = ai.cfg
        if (
            s.llm_provider != "mock"
            or not s.dry_run
            or s.automation_enabled
            or s.nvidia_model != ai.LIGHTNING
            or s.nvidia_max_output_tokens != 256
        ):
            raise ValueError
        if self.live and not re.fullmatch(r"nvapi-[A-Za-z0-9_-]{20,}", key):
            raise ValueError
        self.nim = (
            ai.Nim(
                s.model_copy(
                    update=dict(llm_provider="nim", nvidia_api_key=SecretStr(key))
                ),
                transport,
            )
            if self.live or transport
            else None
        )
        self.simulated = 0

    def stop(self):
        self.stopped = True
        self.pending = None
        self.nim = None

    async def snapshot(self):
        attempts = self.simulated
        tokens = 0
        if self.live:
            async with db.engine.begin() as c:
                await c.run_sync(db.usage.create, checkfirst=True)
                row = (
                    await c.execute(
                        db.usage.select().where(db.usage.c.id == db.today())
                    )
                ).first()
                if row:
                    attempts, tokens = row.attempts, row.tokens
        return dict(
            contacts=[],
            playground=dict(
                live=self.live,
                model=ai.LIGHTNING,
                stopped=self.stopped,
                attempts=attempts,
                tokens=tokens,
                limit=ai.cfg.nvidia_daily_request_limit,
            ),
        )

    def routes(self, app, owner):
        @app.exception_handler(RequestValidationError)
        async def invalid(request, exc):
            return JSONResponse({"detail": "Invalid input"}, status_code=422)

        @app.post("/api/v1/playground/prepare", dependencies=[Depends(owner)])
        async def prepare(data: Prompt):
            if self.stopped or self.busy:
                raise HTTPException(409)
            payload = data.model_dump()
            raw = json.dumps(payload, ensure_ascii=False)
            if len(raw) > ai.cfg.input_limit or re.search(
                r"nvapi-|\b\d{6,16}:[\w-]{20,}|-----BEGIN .*PRIVATE KEY", raw, re.I
            ):
                raise HTTPException(422)
            ticket = secrets.token_urlsafe()
            self.pending = (ticket, time.monotonic() + 90, payload)
            return dict(
                ticket=ticket,
                payload=payload,
                target=conversation.SCRIPTS[conversation.target(payload)],
                topic=conversation.topic(data.message),
            )

        @app.post("/api/v1/playground/confirm", dependencies=[Depends(owner)])
        async def confirm(data: Approval):
            if (
                not self.pending
                or self.busy
                or self.stopped
                or data.ticket != self.pending[0]
            ):
                raise HTTPException(409)
            _, expiry, payload = self.pending
            self.pending = None
            if not data.approve:
                return {"cancelled": True}
            if time.monotonic() > expiry:
                raise HTTPException(409)
            self.busy = True
            day = db.today()
            limit = ai.cfg.nvidia_daily_request_limit

            async def reserve():
                if self.stopped:
                    return False
                if self.live:
                    return await db.count(day, limit) and not self.stopped
                if self.simulated >= limit:
                    return False
                self.simulated += 1
                return True

            try:
                nim = self.nim
                if nim:
                    out, tokens = await nim.infer(
                        payload, reserve, ordinary=True, single=True, playground=True
                    )
                    if self.live:
                        await db.count(day, limit, tokens)
                    metrics = nim.metrics
                else:
                    from app.selective import simulate_reply

                    if not await reserve():
                        raise ai.Unavailable
                    text = payload["message"]
                    if ai.classify(text) in ("spam", "suspicious"):
                        raise ai.Unavailable
                    out = simulate_reply(text, payload["language"])
                    metrics = {}
                if (
                    self.stopped
                    or out.intent in ("spam", "suspicious")
                    or ai.classify(out.reply) in ("spam", "suspicious")
                    or "nvapi-" in out.reply.lower()
                ):
                    raise ai.Unavailable
                reason = conversation.issue(payload, out) if nim else None
                if reason:
                    from app.selective import simulate_reply

                    fallback = simulate_reply(payload["message"], payload["language"])
                    if fallback.intent in (
                        "unknown",
                        "suspicious",
                        "spam",
                    ) or conversation.issue(payload, fallback):
                        return {"blocked": True, "reason": reason}
                    out = fallback
                return dict(
                    reason=reason,
                    reply=out.reply,
                    language=out.language,
                    intent=out.intent,
                    metrics=metrics,
                )
            except Exception:
                return {"blocked": True}
            finally:
                self.busy = False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--nim", action="store_true")
    args = parser.parse_args()
    if (
        not sys.stdin.isatty()
        or not sys.stderr.isatty()
        or not Path("../frontend/dist/index.html").is_file()
    ):
        raise ValueError
    logging.disable(logging.CRITICAL)
    password = hidden("Temporary dashboard password (12+ characters): ")
    if len(password) < 12 or password.startswith("nvapi-"):
        raise ValueError
    lab = Lab(hidden("Fresh NVIDIA key (hidden, memory only): ") if args.nim else "")
    if args.nim and not lab.live:
        raise ValueError
    print("Open http://127.0.0.1:18949 · no Telegram · Ctrl+C closes the session")
    uvicorn.run(
        dashboard(lab, password),
        host="127.0.0.1",
        port=18949,
        access_log=False,
        log_config=None,
        proxy_headers=False,
    )


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt):
        raise SystemExit(
            "Playground closed. Check inputs, port and frontend build."
        ) from None
