import asyncio
import json
import secrets
import time

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import create_async_engine
from test_polling import Fixture

from app import ai, db
from app.controlled import QUESTION, Approval, Controlled

pytestmark = pytest.mark.asyncio


class Demo(Fixture):
    def __init__(self, send=True):
        super().__init__()
        self.inputs = []
        self.sent = []
        self.failure = ""
        self.rx = Controlled(
            self.secret,
            11,
            22,
            secrets.token_urlsafe(),
            enable_send=send,
            transport=self.transport,
            nim_transport=httpx.MockTransport(self.nim),
        )

    async def nim(self, req):
        payload = json.loads(req.content)
        self.inputs.append(json.loads(payload["messages"][1]["content"]))
        out = ai.mock(QUESTION, "recruitment")
        if self.failure == "schema":
            out.intent = "spam"
        return httpx.Response(
            200,
            json=dict(
                model=ai.LIGHTNING,
                usage=dict(prompt_tokens=10, completion_tokens=5, total_tokens=15),
                choices=[
                    dict(
                        finish_reason="stop",
                        message=dict(content=out.model_dump_json()),
                    )
                ],
            ),
        )

    async def respond(self, req):
        if req.url.path.endswith("/sendMessage"):
            data = json.loads(req.content)
            self.sent.append(data)
            if self.failure == "timeout":
                raise httpx.ReadTimeout("synthetic")
            return httpx.Response(
                200,
                json=dict(
                    ok=True,
                    result=dict(
                        chat=dict(id=22),
                        business_connection_id="alpha",
                        message_id=20,
                        text=data["text"],
                    ),
                ),
            )
        if req.url.path.endswith("/getBusinessConnection") and self.failure == "stop":
            self.rx.stop()
        return await super().respond(req)

    async def start(self, sender=22):
        await self.rx.preflight(self.transport)
        await self.rx.handle(self.transport, self.msg(sender=sender))

    def action(self, action, text=""):
        return self.rx.act(Approval(action=action, ticket=self.rx.ticket, text=text))


@pytest.fixture(autouse=True)
async def storage(monkeypatch, tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///" + str(tmp_path / "test.db"))
    monkeypatch.setattr(db, "engine", engine)
    yield
    await engine.dispose()


async def test_approval():
    f = Demo()
    await f.start(44)
    with pytest.raises(HTTPException):
        await f.action("generate")
    assert not f.inputs
    await f.start()
    assert not f.inputs
    await asyncio.gather(
        f.action("generate"), f.action("generate"), return_exceptions=True
    )
    assert f.inputs == [{"message": QUESTION}]
    assert (
        f.rx.view()["metrics"]["total"] == 15 and f.rx.draft["intent"] == "recruitment"
    )
    async with db.engine.connect() as c:
        row = (await c.execute(db.usage.select())).one()
        assert row.attempts == 1 and row.tokens == 15
    await f.action("prepare", "edited")
    assert not f.sent
    with pytest.raises(HTTPException):
        await f.action("send", "changed")
    await asyncio.gather(
        f.action("send", "edited"), f.action("send", "edited"), return_exceptions=True
    )
    assert f.rx.phase == "accepted" and len(f.sent) == 1
    assert f.sent[0]["chat_id"] == 22 and f.sent[0]["text"] == "edited"
    assert f.sent[0]["reply_parameters"]["message_id"] == 5
    other = Demo()
    await other.start()
    await other.action("generate")
    assert not other.inputs


@pytest.mark.parametrize("failure", ["budget", "schema", "revoked", "edit"])
async def test_draft_blocks(failure):
    f = Demo()
    await f.start()
    f.failure = failure
    if failure == "budget":
        await f.rx.claim("seed")
        async with db.engine.begin() as c:
            await c.execute(
                db.usage.insert().values(id=db.today(), attempts=200, tokens=0)
            )
    if failure == "revoked":
        f.connection["is_enabled"] = False
    if failure == "edit":
        await f.rx.handle(f.transport, f.msg(kind="edited_business_message"))
        with pytest.raises(HTTPException):
            await f.action("generate")
    else:
        await f.action("generate")
    assert not f.rx.draft and not f.sent
    assert len(f.inputs) == int(failure == "schema")
    if failure == "budget":
        assert f.rx.phase == "budget exhausted"


@pytest.mark.parametrize(
    "failure", ["revoked", "stop", "expired", "reject", "locked", "timeout", "deleted"]
)
async def test_send_blocks(failure):
    f = Demo(send=failure != "locked")
    await f.start()
    await f.action("generate")
    assert f.rx.draft
    if failure == "locked":
        with pytest.raises(HTTPException):
            await f.action("prepare", "ok")
        return
    await f.action("prepare", "ok")
    f.failure = failure
    if failure == "revoked":
        f.connection["rights"]["can_reply"] = False
    if failure == "expired":
        f.rx.received = int(time.time()) - 86401
    if failure == "reject":
        await f.action("reject")
    if failure == "deleted":
        await f.rx.handle(
            f.transport,
            dict(
                deleted_business_messages=dict(
                    chat=dict(id=22, type="private"),
                    business_connection_id="alpha",
                    message_ids=[5],
                )
            ),
        )
    if failure not in ("reject", "deleted"):
        await f.action("send", "ok")
    with pytest.raises(HTTPException):
        await f.action("send", "ok")
    assert len(f.sent) == int(failure == "timeout")
    if failure == "timeout":
        assert f.rx.phase == "uncertain"
