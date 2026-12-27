"""Local, deliberately narrow extension of the one-message Telegram receiver."""

import hashlib
import json
import secrets
import time

import httpx
from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import JSON, Column, MetaData, String, Table

from . import ai, conversation, db
from .polling import Halt, Receiver

QUESTION = "Could we discuss a Python developer vacancy?"
receipts = Table(
    "controlled_attempts",
    MetaData(),
    Column("id", String, primary_key=True),
    Column("metrics", JSON),
)


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str
    ticket: str
    text: str = Field(default="", max_length=800)


class Controlled(Receiver):
    def __init__(
        self,
        token,
        owner,
        sender,
        key,
        *,
        enable_send=False,
        transport=None,
        nim_transport=None,
    ):
        super().__init__(token, owner, sender, transport)
        s = ai.cfg
        if (
            s.llm_provider != "mock"
            or s.automation_enabled
            or not s.dry_run
            or s.nvidia_model != ai.LIGHTNING
            or s.nvidia_max_output_tokens != 256
            or not 1 <= s.nvidia_daily_request_limit <= 200
            or len(key) < 20
            or not key.isascii()
            or not key.isprintable()
            or " " in key
            or bool(transport) != bool(nim_transport)
        ):
            raise Halt("Check mock settings and dedicated NVIDIA credential")
        self.nim = ai.Nim(
            s.model_copy(
                update={"llm_provider": "nim", "nvidia_api_key": SecretStr(key)}
            ),
            nim_transport,
        )
        self.challenge = QUESTION + " " + self.challenge
        self.enable_send = enable_send
        self.draft = None
        self.metrics = {}
        self.phase = "eligible"
        self.ticket = secrets.token_urlsafe()
        self.received = 0

    def stop(self, reason="Stopped"):
        self.draft = None
        if self.phase == "dispatching":
            reason += " · delivery uncertain, do not retry"
        super().stop(reason)

    async def handle(self, client, u):
        before = self.mid
        await super().handle(client, u)
        if before is None and self.message:
            self.received = u["business_message"]["date"]
            self.status = "One test message received"
        if not self.message:
            self.draft = None

    def view(self):
        if not self.message or self.stopped:
            return None
        return dict(
            phase=self.phase,
            ticket=self.ticket,
            draft=self.draft,
            metrics=self.metrics,
            send=self.enable_send,
            question=QUESTION,
        )

    def guard(self):
        if (
            self.stopped
            or not self.message
            or not self.connection
            or not self.mid
            or not 0 <= time.time() - self.received < 86400
            or time.time() - self.started >= 300
        ):
            raise Halt("Expired or withdrawn message")

    def fingerprint(self, kind):
        return hashlib.sha256(
            json.dumps(
                [kind, self.bot_id, self.owner, self.sender, self.connection, self.mid]
            ).encode()
        ).hexdigest()

    async def claim(self, kind):
        async with db.engine.begin() as c:
            await c.run_sync(receipts.create, checkfirst=True)
            await c.run_sync(db.usage.create, checkfirst=True)
            await c.execute(receipts.insert().values(id=self.fingerprint(kind)))

    async def generate(self, client):
        await self.claim("infer")
        day = db.today()
        limit = self.nim.s.nvidia_daily_request_limit

        async def reserve():
            await self.check(client, self.connection)
            self.guard()
            if not await db.count(day, limit):
                raise Halt("Daily budget reached")
            self.guard()
            return True

        result, tokens = await self.nim.infer(
            {"message": QUESTION}, reserve, single=True
        )
        self.metrics = self.nim.metrics
        await db.count(day, limit, tokens)
        async with db.engine.begin() as c:
            await c.execute(
                receipts.update()
                .where(receipts.c.id == self.fingerprint("infer"))
                .values(metrics=self.metrics)
            )
        self.guard()
        if self.token.get_secret_value() in result.reply or conversation.commitment(
            result.reply
        ):
            raise Halt("Unsafe draft")
        self.draft = dict(intent=result.intent, text=result.reply)
        self.phase = "review"

    async def deliver(self, client, text):
        await self.claim("send")
        await self.check(client, self.connection)
        self.guard()
        self.phase = "dispatching"
        result = await self._post(
            client,
            "sendMessage",
            dict(
                business_connection_id=self.connection,
                chat_id=self.sender,
                text=text,
                reply_parameters=dict(
                    message_id=self.mid, allow_sending_without_reply=False
                ),
                link_preview_options=dict(is_disabled=True),
            ),
        )
        if (
            result.get("business_connection_id") != self.connection
            or result["chat"]["id"] != self.sender
            or result.get("text") != text
            or type(result.get("message_id")) is not int
            or result["message_id"] <= 0
        ):
            raise Halt("Uncertain delivery")
        self.phase = "accepted"
        self.draft = None

    async def act(self, data):
        action = data.action
        allowed = {
            "eligible": {"generate"},
            "review": {"reject", "prepare"},
            "confirm": {"reject", "send", "back"},
        }
        if (
            not self.view()
            or data.ticket != self.ticket
            or action not in allowed.get(self.phase, set())
        ):
            raise HTTPException(409)
        self.ticket = secrets.token_urlsafe()
        if action == "reject":
            self.draft = None
            self.phase = "rejected"
            return
        if action == "back":
            self.phase = "review"
            return
        if action == "prepare":
            if (
                not self.enable_send
                or not data.text.strip()
                or any(
                    v in data.text
                    for v in (
                        self.token.get_secret_value(),
                        self.nim.s.nvidia_api_key.get_secret_value(),
                    )
                )
            ):
                raise HTTPException(403)
            self.draft["text"] = data.text.strip()
            self.phase = "confirm"
            return
        if action == "send" and (
            not self.enable_send or data.text != self.draft["text"]
        ):
            raise HTTPException(403)
        self.phase = "generating" if action == "generate" else "checking"
        try:
            self.guard()
            async with self.transport or httpx.AsyncHTTPTransport(
                trust_env=False, retries=0
            ) as client:
                if action == "generate":
                    await self.generate(client)
                else:
                    await self.deliver(client, data.text)
        except Exception as exc:
            if self.phase == "dispatching":
                self.phase = "uncertain"
            elif isinstance(exc, Halt) and str(exc) == "Daily budget reached":
                self.phase = "budget exhausted"
            else:
                self.phase = "blocked"
            self.draft = None

    def routes(self, app, owner):
        @app.post("/api/v1/controlled", dependencies=[Depends(owner)])
        async def control(data: Approval):
            await self.act(data)
            return {"phase": self.phase}
