import asyncio
import json
import time

import httpx
import pytest
from test_app import api, dash  # noqa: F401

from app import main, policy, providers
from app.ig_delivery import Delivery
from instagram_link import ACCOUNT


def msg(mid="1", text="hi", sender="3"):
    return providers.Incoming(
        contact="instagram:" + sender, event=mid, text=text, sent_at=int(time.time())
    )


@pytest.fixture
async def pilot(api, monkeypatch):  # noqa: F811
    calls = []

    def post(r):
        calls.append(r)
        return httpx.Response(200, json={"recipient_id": "3", "message_id": "ok"})

    d = Delivery("test", transport=httpx.MockTransport(post))
    d.sender = "instagram:3"
    monkeypatch.setattr(main.app.state, "ig_delivery", d, raising=False)
    await api.post("rules", json={"platforms": ["instagram"]})
    await api.post("contacts/instagram:3", json={"mode": "DRAFT_ONLY"})
    return api, d, calls


async def test_edit_and_double_click(pilot):
    c, d, calls = pilot
    assert await d.process(msg(sender="4")) == "blocked"
    assert await d.process(msg()) == "draft"
    assert await d.process(msg()) == "duplicate"
    eid = (await dash(c))["events"][0]["id"]

    async def send():
        return await c.post("instagram/send/" + eid, json={"reply": "edited"})

    results = await asyncio.gather(send(), send())
    assert sorted(r.status_code for r in results) == [200, 409]
    assert len(calls) == 1
    assert str(calls[0].url) == f"https://graph.instagram.com/v27.0/{ACCOUNT}/messages"
    assert json.loads(calls[0].content) == {
        "recipient": {"id": "3"},
        "message": {"text": "AI assistant · edited"},
    }
    assert (await dash(c))["events"][0]["state"] == "sent"


@pytest.mark.parametrize(
    "action", ["ignore", "reject", "stop", "pause", "session", "expired"]
)
async def test_recheck(pilot, action):
    c, d, calls = pilot
    await d.process(msg())
    eid = (await dash(c))["events"][0]["id"]
    if action == "stop":
        await c.post("automation/emergency-stop")
    elif action == "session":
        d.fresh.clear()
    elif action == "pause":
        await c.post("contacts/instagram:3", json={"mode": "PAUSED", "revision": 1})
    elif action == "expired":
        from app import db

        async with db.engine.begin() as conn:
            await conn.execute(
                db.events.update().values(body={"sent_at": int(time.time()) - 86401})
            )
    else:
        await c.post("approvals/" + eid, json={"action": action})
    assert (
        await c.post("instagram/send/" + eid, json={"reply": "hey"})
    ).status_code == 409
    assert not calls


async def test_auto(pilot, monkeypatch):
    c, d, calls = pilot
    from app import ai

    original = ai.mock

    def simple(text, kind):
        return original(text, kind).model_copy(
            update={"reply": "Hey!" if text == "hi" else "Longer reply needs review"}
        )

    monkeypatch.setattr(ai, "mock", simple)
    d.auto = True
    monkeypatch.setattr(policy, "pilot_auto_contact", d.sender)
    assert await d.process(msg()) == "draft"
    assert not calls
    await c.post("contacts/instagram:3", json={"mode": "AUTO_REPLY", "revision": 1})
    assert await d.process(msg("long", "hello")) == "draft"
    assert await d.process(msg("2")) == "sent"
    assert json.loads(calls[0].content)["message"]["text"] == "AI assistant · Hello!"
    assert await d.process(msg("3")) == "draft"
    assert await d.process(msg("4", "shall we watch a movie?")) == "draft"
    assert (await dash(c))["events"][0]["body"]["owner_request"]
    assert len(calls) == 1


async def test_timeout(pilot):
    c, d, calls = pilot

    def timeout(r):
        calls.append(r)
        raise httpx.ReadTimeout("timeout")

    d.transport = httpx.MockTransport(timeout)
    await d.process(msg())
    eid = (await dash(c))["events"][0]["id"]
    assert await d.send(eid, "hey") == "uncertain"
    assert await d.process(msg()) == "duplicate"
    assert len(calls) == 1


@pytest.mark.parametrize(
    "status,data,outcome,disabled",
    [
        (400, {"error": {"code": 190}}, "failed", True),
        (200, {"message_id": "x", "recipient_id": "other"}, "uncertain", False),
        (502, {}, "uncertain", False),
    ],
)
async def test_meta_errors(pilot, status, data, outcome, disabled):
    c, d, calls = pilot

    def respond(r):
        calls.append(r)
        return httpx.Response(status, json=data)

    d.transport = httpx.MockTransport(respond)
    await d.process(msg())
    eid = (await dash(c))["events"][0]["id"]
    assert await d.send(eid, "hello") == outcome
    assert d.stopped == disabled
    assert len(calls) == 1


async def test_live_pair_to_manual_approval(pilot, monkeypatch):
    import hmac

    from app import ai
    from instagram_pilot import Session

    c, d, calls = pilot
    key = "synthetic"
    monkeypatch.setattr(ai.cfg, "instagram_secret", ai.SecretStr(key))
    monkeypatch.setattr(ai.cfg, "instagram_account", ACCOUNT)
    s = Session()
    d.sender = None
    s.delivery = d
    q = asyncio.Queue(maxsize=2)
    items = [
        dict(
            sender={"id": sender},
            recipient={"id": ACCOUNT},
            timestamp=int(time.time() * 1000),
            message={"mid": str(i), "text": text},
        )
        for i, (sender, text) in enumerate(
            [
                ("3", s.code),
                ("4", "other"),
                ("3", "PAIR old"),
                ("3", "hello"),
                ("3", "new message"),
            ]
        )
    ]
    raw = json.dumps(
        {"object": "instagram", "entry": [{"id": ACCOUNT, "messaging": items}]}
    ).encode()
    await s.consume(
        httpx.Response(
            200,
            content=raw,
            headers={
                "x-hub-signature-256": "sha256="
                + hmac.digest(key.encode(), raw, "sha256").hex()
            },
        ),
        q,
    )
    assert d.sender == "instagram:3" and q.qsize() == 2
    await s.process(q.get_nowait())
    assert not calls
    eid = (await dash(c))["events"][0]["id"]
    result = await c.post("instagram/send/" + eid, json={"reply": "edited reply"})
    assert result.json() == {"delivery": "sent"} and len(calls) == 1
