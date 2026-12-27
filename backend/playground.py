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
from sqlalchemy.exc import SQLAlchemyError

from app import ai, conversation, db
from receive import dashboard, hidden

FAILURES = {
    "AUTHENTICATION_FAILED": "NVIDIA rejected authentication. Check the dedicated key locally.",
    "ACCESS_DENIED": "NVIDIA denied access. Check model permissions for this account.",
    "ENDPOINT_NOT_FOUND": "The selected endpoint or model was not found.",
    "REQUEST_REJECTED": "NVIDIA rejected the request. Check model parameters and structured output support.",
    "RATE_LIMITED": "NVIDIA rate limited the request. This is separate from the local daily budget.",
    "COOLDOWN": "Local protection paused requests. No request was sent.",
    "DAILY_LIMIT": "The local daily attempt limit was reached. No request was sent.",
    "API_TIMEOUT": "NVIDIA did not respond in time. The attempt may still count.",
    "NETWORK_ERROR": "Connection to NVIDIA failed. Check network and TLS settings.",
    "MODEL_GONE": "NVIDIA reports this endpoint is gone. No draft was generated.",
    "PROVIDER_ERROR": "The provider returned an error.",
    "INVALID_RESPONSE": "Unexpected provider response format.",
    "INVALID_JSON": "The model response was not valid JSON.",
    "EMPTY_RESPONSE": "The model returned no usable content.",
    "INCOMPLETE_RESPONSE": "The model stopped without a complete result.",
    "OUTPUT_TRUNCATED": "The response reached its output limit. Shorten the input or requested reply.",
    "MODEL_MISMATCH": "The returned model identity did not match the approved model.",
    "INVALID_USAGE": "The provider token counts were missing or inconsistent.",
    "SCHEMA_VALIDATION_FAILED": "The model output did not match the expected fields.",
    "QUALITY_CHECK_FAILED": "The reply failed validation or safety checks and was withheld.",
    "USAGE_STORAGE_ERROR": "Local usage storage failed. Check the database before making another request.",
    "INTERNAL_ERROR": "Local processing failed. Check your installation and restart the playground.",
    "STOPPED": "This session has ended.",
}


def failure(exc):
    code = exc.code if exc.code in FAILURES else "INTERNAL_ERROR"
    return dict(
        blocked=True,
        code=code,
        reason=FAILURES[code],
        http=exc.status,
        retry_after=exc.wait,
        field=exc.field,
    )


class Prompt(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    source: Literal["auto", "romanized_telugu", "hinglish"] = "auto"
    message: str = Field(min_length=1, max_length=700)
    language: Literal[
        "match", "english", "telugu", "hindi", "hinglish", "romanized_telugu"
    ] = "match"
    instructions: str = Field("", max_length=360)
    owner_facts: str = Field("", max_length=180)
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
            if data.source != "auto" and not self.nim:
                raise HTTPException(422)
            payload = data.model_dump(
                exclude={"source"} if data.source == "auto" else set()
            )
            model = ai.LIGHTNING
            if not data.owner_facts:
                payload.pop("owner_facts")
            raw = json.dumps(payload, ensure_ascii=False)
            if len(raw) > ai.cfg.input_limit or re.search(
                r"nvapi-|\b\d{6,16}:[\w-]{20,}|-----BEGIN .*PRIVATE KEY", raw, re.I
            ):
                raise HTTPException(422)
            ticket = secrets.token_urlsafe()
            self.pending = (ticket, time.monotonic() + 90, (model, payload))
            return dict(
                model=model,
                ticket=ticket,
                payload=payload,
                target=conversation.SCRIPTS[
                    data.source
                    if data.source != "auto" and data.language == "match"
                    else data.language
                ],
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
            _, expiry, approved = self.pending
            self.pending = None
            if not data.approve:
                return {"cancelled": True}
            if time.monotonic() > expiry:
                raise HTTPException(409)
            model, payload = approved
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
                        payload,
                        reserve,
                        ordinary=True,
                        single=True,
                        playground=True,
                    )
                    if self.live:
                        await db.count(day, limit, tokens)
                    metrics = nim.metrics
                else:
                    from app.selective import simulate_reply

                    if not await reserve():
                        raise ai.Unavailable("DAILY_LIMIT")
                    text = payload["message"]
                    if ai.classify(text) in ("spam", "suspicious"):
                        raise ai.Unavailable("QUALITY_CHECK_FAILED")
                    out = simulate_reply(text, payload["language"])
                    metrics = {}
                if (
                    self.stopped
                    or out.intent in ("spam", "suspicious")
                    or ai.classify(out.reply) in ("spam", "suspicious")
                    or "nvapi-" in out.reply.lower()
                ):
                    raise ai.Unavailable("QUALITY_CHECK_FAILED")
                reading = {}
                mismatch = False
                if isinstance(out, ai.InterpretedDraft):
                    reading = dict(normalized=out.normalized, meaning=out.meaning)
                    if any(
                        not v.strip()
                        or "nvapi-" in v.lower()
                        or ai.classify(v) in ("spam", "suspicious")
                        for v in reading.values()
                    ):
                        raise ai.Unavailable("QUALITY_CHECK_FAILED")
                    if (
                        payload["language"] == "match"
                        and out.language != payload["source"]
                    ):
                        mismatch = True
                reason = conversation.playground_review(payload, out) if nim else None
                # This isolated lab exposes the actual draft for evaluation only.
                # Delivery continues to apply the stricter policy in Selective.
                return dict(
                    model=model,
                    reason="Check reply language against selected input"
                    if mismatch
                    else reason,
                    **reading,
                    reply=out.reply,
                    language=out.language,
                    intent=out.intent,
                    metrics=metrics,
                )
            except ai.Unavailable as exc:
                return failure(ai.Unavailable("STOPPED") if self.stopped else exc)
            except SQLAlchemyError:
                return failure(ai.Unavailable("USAGE_STORAGE_ERROR"))
            except Exception:
                return failure(ai.Unavailable("INTERNAL_ERROR"))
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
