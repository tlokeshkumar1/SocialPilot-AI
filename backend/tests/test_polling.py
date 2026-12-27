import asyncio
import json
import secrets
import time

import httpx
import pytest

from app.polling import UPDATES, Halt, Receiver
from receive import dashboard

pytestmark = pytest.mark.asyncio


class Fixture:
    def __init__(self):
        self.secret = "123:" + secrets.token_urlsafe(24)
        self.bot = {
            "id": 123,
            "username": "LokeshSocialPilotBot",
            "is_bot": True,
            "can_connect_to_business": True,
        }
        self.hook = {"url": ""}
        self.connection = {
            "user": {"id": 11},
            "id": "alpha",
            "rights": {"can_reply": True, "can_read_messages": True},
            "is_enabled": True,
        }
        self.updates = []
        self.calls = []
        self.transport = httpx.MockTransport(self.respond)
        self.rx = Receiver(self.secret, 11, 22, self.transport)

    async def respond(self, req):
        method = req.url.path.split("/")[-1]
        self.calls.append((method, json.loads(req.content)))
        if method == "getUpdates" and not self.updates:
            await asyncio.sleep(60)
        value = (
            self.updates.pop(0)
            if method == "getUpdates"
            else {
                "getMe": self.bot,
                "getWebhookInfo": self.hook,
                "getBusinessConnection": self.connection,
            }[method]
        )
        return httpx.Response(200, json={"ok": True, "result": value})

    def msg(self, uid=1, sender=22, text=None, kind="business_message", mid=5):
        return {
            "update_id": uid,
            kind: {
                "business_connection_id": "alpha",
                "chat": {"id": sender, "type": "private"},
                "from": {"id": sender, "is_bot": False},
                "date": int(time.time()),
                "message_id": mid,
                "text": text or self.rx.challenge,
            },
        }

    def grant(self):
        return {"update_id": 0, "business_connection": self.connection}


@pytest.mark.parametrize(
    "bad", ["bot", "webhook", "owner", "reply", "extra", "disabled"]
)
async def test_fail_closed(bad):
    f = Fixture()
    if bad == "bot":
        f.bot["username"] = "wrong"
    if bad == "webhook":
        f.hook["url"] = "https://example.invalid"
    if bad == "owner":
        f.connection["user"]["id"] = 44
    if bad == "reply":
        f.connection["rights"]["can_reply"] = False
    if bad == "extra":
        f.connection["rights"]["can_delete_all_messages"] = True
    if bad == "disabled":
        f.connection["is_enabled"] = False
    f.updates = [[f.msg()]]
    f.updates[0][0]["business_message"]["date"] += 5
    await asyncio.wait_for(f.rx.run(), 2)
    assert f.rx.stopped and f.rx.message is None
    if bad in ("webhook", "bot"):
        assert not any(k == "getUpdates" for k, _ in f.calls)


async def test_offsets_and_minimization(caplog, capsys):
    caplog.set_level("INFO")
    f = Fixture()
    r = f.rx
    await r.preflight(f.transport)
    old = f.msg(3)
    old["business_message"]["date"] -= 90
    f.updates = [
        [f.grant(), f.msg(1, 44, "unauthorized"), f.msg(2, text="unrelated"), old],
        [f.msg(4), f.msg(4), f.msg(5, mid=6)],
        [f.msg(6, kind="edited_business_message")],
    ]
    await r.poll(f.transport)
    assert r.message is None
    await r.poll(f.transport)
    assert r.mid == 5 and r.message["body"]["text"] == r.challenge
    await r.poll(f.transport)
    assert r.message is None and "edited" in r.status
    args = [a for k, a in f.calls if k == "getUpdates"]
    assert [a.get("offset") for a in args] == [None, 4, 6]
    assert args[0]["allowed_updates"] == list(UPDATES)
    assert all(x not in caplog.text for x in [f.secret, "unauthorized", r.challenge])
    out = capsys.readouterr().out
    assert "Diagnostic: updates returned" in out
    assert "Diagnostic: sender match False" in out
    assert "phrase match True" in out
    assert all(x not in out for x in (f.secret, "unauthorized", "unrelated", r.challenge, "alpha"))
    with pytest.raises(Halt):
        await r.call(f.transport, "sendMessage")


@pytest.mark.parametrize("early", [True, False])
async def test_delete(early):
    f = Fixture()
    await f.rx.preflight(f.transport)
    deleted = {
        "update_id": 2,
        "deleted_business_messages": {
            "chat": {"id": 22, "type": "private"},
            "business_connection_id": "alpha",
            "message_ids": [5],
        },
    }
    for u in [deleted, f.msg()] if early else [f.msg(), deleted]:
        await f.rx.handle(f.transport, u)
    assert not f.rx.message


async def test_revoke():
    f = Fixture()
    f.updates = [
        [f.msg()],
        [
            {
                "update_id": 2,
                "business_connection": {**f.connection, "is_enabled": False},
            }
        ],
    ]
    await f.rx.run()
    assert f.rx.stopped and not f.rx.message and "revoked" in f.rx.status


async def test_receive_only_dashboard():
    f = Fixture()
    pw = secrets.token_urlsafe()
    f.updates = [[f.msg()]]
    f.updates[0][0]["business_message"]["date"] += 5
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=dashboard(f.rx, pw)),
        base_url="http://127.0.0.1/api/v1/",
    ) as client:
        assert (await client.get("dashboard")).status_code in (401, 403)
        assert not f.calls
        t = (await client.post("auth/login", json={"password": pw})).json()
        client.headers["Authorization"] = "Bearer " + t["access"]
        await asyncio.sleep(0.05)
        response = await client.get("dashboard")
        assert len(response.json()["events"]) == 1 and "alpha" not in response.text
        for path in ["simulate", "approvals/test", "setup/nvidia", "draft/test"]:
            assert (await client.post(path)).status_code in (404, 405)
        await client.post("automation/emergency-stop")
        await asyncio.sleep(0.01)
        assert f.rx.task.done() and not (await client.get("dashboard")).json()["events"]

async def test_diagnostic_failure_does_not_change_filter():
    f = Fixture()
    await f.rx.preflight(f.transport)
    u = f.msg(sender=44)
    u["business_message"]["date"] = "invalid"
    await f.rx.handle(f.transport, u)
    assert f.rx.message is None