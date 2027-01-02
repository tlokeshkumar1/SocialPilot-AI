import hmac
import json
from unittest.mock import AsyncMock

import httpx
import pytest
from test_app import api, dash  # noqa: F401
from test_ig_delivery import msg, pilot  # noqa: F401

from app import ai, main, policy
from app.ig_chat import eligible
from instagram_link import ACCOUNT
from instagram_pilot import Session


def sample(**kw):
    return dict(
        dict(
            text="hi",
            reply="Hey there!",
            language="english",
            ig_chat=True,
            intent="unknown",
            risk_level="low",
            confidence=0.98,
            requires_approval=False,
            suggested_action="draft",
        ),
        **kw,
    )


@pytest.mark.parametrize(
    "text,reply,lang",
    [
        ("hi", "Hello there!", "english"),
        ("kaise ho", "Main badhiya hoon!", "hinglish"),
        ("ఎలా ఉన్నావు", "బాగున్నాను!", "telugu"),
        ("ela unnav", "Bagunnanu! Nuvvu?", "romanized_telugu"),
    ],
)
def test_languages(text, reply, lang):
    assert eligible(sample(text=text, reply=reply, language=lang), "Lokesh")


@pytest.mark.parametrize(
    "kw",
    [
        {"text": "hi send otp"},
        {"reply": "I'll pay tomorrow"},
        {"reply": "my address is private"},
        {"text": "movie?"},
        {"confidence": 0.89},
        {"requires_approval": True},
        {"reply": "Lokesh is fine"},
        {"reply": "You won a prize"},
        {"reply": "https://example.org"},
        {"owner_request": True},
        {"risk_level": "high"},
    ],
)
def test_review(kw):
    assert not eligible(sample(**kw), "Lokesh")


async def test_chat(pilot, monkeypatch):  # noqa: F811
    c, d, calls = pilot
    d.chat = d.auto = True
    monkeypatch.setattr(policy, "pilot_chat_contact", d.sender)
    monkeypatch.setattr(policy, "pilot_auto_contact", d.sender)
    monkeypatch.setattr(ai.cfg, "llm_provider", "nim")
    out = sample()
    del out["text"], out["ig_chat"]
    infer = AsyncMock(return_value=(ai.InstagramChat(**out), 12))
    monkeypatch.setattr(policy.nim, "infer", infer)
    await c.post(
        "rules", json={"platforms": ["instagram"], "memory": True, "revision": 1}
    )
    await c.post("contacts/instagram:3", json={"mode": "AUTO_REPLY", "revision": 1})
    assert await d.process(msg()) == "sent"
    assert (
        json.loads(calls[0].content)["message"]["text"] == "AI assistant · Hey there!"
    )
    assert await d.process(msg("2", "how are you")) == "draft"
    assert infer.await_args.args[0]["history"] == [
        {"incoming": "hi", "sent": "AI assistant · Hey there!"}
    ]
    assert await d.process(msg("3", "discount sale")) == "ignore"
    assert await d.process(msg("4", "shall we watch a movie?")) == "draft"
    assert (await dash(c))["events"][0]["body"]["owner_request"]
    await c.post("automation/emergency-stop")
    assert await d.process(msg("5")) == "blocked"
    assert len(calls) == 1


async def test_resume_and_owner(pilot, monkeypatch):  # noqa: F811
    c, d, calls = pilot
    s = Session()
    s.remember = True
    await s.bind(d.sender)
    s = Session()
    s.delivery = d
    await s.restore()
    assert s.sender == d.sender
    monkeypatch.setattr(ai.cfg, "instagram_account", ACCOUNT)
    monkeypatch.setattr(ai.cfg, "instagram_secret", ai.SecretStr("synthetic"))

    def event(mid):
        raw = json.dumps(
            {
                "object": "instagram",
                "entry": [
                    {
                        "id": ACCOUNT,
                        "messaging": [
                            dict(
                                sender={"id": ACCOUNT},
                                recipient={"id": "3"},
                                message={"mid": mid, "is_echo": True},
                            )
                        ],
                    }
                ],
            }
        ).encode()
        return httpx.Response(
            200,
            content=raw,
            headers={
                "x-hub-signature-256": "sha256="
                + hmac.digest(b"synthetic", raw, "sha256").hex()
            },
        )

    d.sent_ids.append("ours")
    await s.consume(event("ours"))
    assert not d.stopped
    await s.consume(event("owner"))
    assert d.stopped and d.takeover
    assert (await dash(c))["contacts"][0]["policy"]["takeover"]
    monkeypatch.setattr(main.app.state, "instagram_bridge", True, raising=False)
    assert (await c.post("setup/instagram/revoke")).status_code == 200
    with pytest.raises(SystemExit, match="No saved pairing"):
        await Session().restore()


async def test_signed_echo_forward(monkeypatch):
    from unittest.mock import Mock

    from instagram_render import create_app
    from instagram_verify import PATH

    monkeypatch.setenv("VERIFY_TOKEN", "v" * 32)
    monkeypatch.setenv("META_APP_SECRET", "synthetic")
    monkeypatch.delenv("SOCIALPILOT_AUDIT_META_ID", raising=False)
    app = create_app()
    app.state.live_delivery = Mock()
    raw = json.dumps(
        {
            "object": "instagram",
            "entry": [
                {
                    "id": ACCOUNT,
                    "messaging": [
                        {
                            "sender": {"id": ACCOUNT},
                            "recipient": {"id": "3"},
                            "message": {"is_echo": True, "mid": "owner"},
                        }
                    ],
                }
            ],
        }
    ).encode()
    sig = "sha256=" + hmac.digest(b"synthetic", raw, "sha256").hex()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="https://test"
    ) as c:
        assert (await c.post(PATH, content=raw)).status_code == 403
        app.state.live_delivery.assert_not_called()
        assert (
            await c.post(PATH, content=raw, headers={"x-hub-signature-256": sig})
        ).status_code == 200
        app.state.live_delivery.assert_called_once_with(raw, sig)


async def test_nim_schema():
    async def reserve():
        return True

    def handler(request):
        payload = json.loads(request.content)
        schema = payload["response_format"]["json_schema"]["schema"]
        assert schema["properties"]["requires_approval"]["type"] == "boolean"
        data = sample()
        del data["text"], data["ig_chat"]
        return httpx.Response(
            200,
            json={
                "model": ai.LIGHTNING,
                "choices": [
                    {"finish_reason": "stop", "message": {"content": json.dumps(data)}}
                ],
                "usage": {"total_tokens": 10},
            },
        )

    nim = ai.Nim(ai.cfg, httpx.MockTransport(handler))
    out, _ = await nim.infer(
        dict(
            message="hi",
            ig_chat=True,
            channel="instagram",
            profile={"owner": "Lokesh", "assistant": "J.A.R.V.I.S"},
            history=[],
            style="Friendly",
            summary="",
            unanswered=[],
        ),
        reserve,
    )
    assert out.requires_approval is False


@pytest.mark.parametrize(
    "echo,success,paused",
    [
        ("ours", True, False),
        ("owner", True, True),
        ("ours", False, True),
        (None, True, True),
    ],
)
async def test_echo_during_send(pilot, monkeypatch, echo, success, paused):  # noqa: F811
    import asyncio

    c, d, calls = pilot
    s = Session()
    s.delivery = d
    await s.bind(d.sender)
    monkeypatch.setattr(ai.cfg, "instagram_account", ACCOUNT)
    monkeypatch.setattr(ai.cfg, "instagram_secret", ai.SecretStr("synthetic"))
    started = asyncio.Event()
    release = asyncio.Event()

    async def post(r):
        calls.append(r)
        started.set()
        await release.wait()
        if not success:
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(200, json={"recipient_id": "3", "message_id": "ours"})

    d.transport = httpx.MockTransport(post)
    assert await d.process(msg()) == "draft"
    eid = (await dash(c))["events"][0]["id"]
    send = asyncio.create_task(d.send(eid, "hi"))
    await asyncio.wait_for(started.wait(), 2)
    raw = json.dumps(
        {
            "object": "instagram",
            "entry": [
                {
                    "id": ACCOUNT,
                    "messaging": [
                        dict(
                            sender={"id": ACCOUNT},
                            recipient={"id": "3"},
                            message={
                                "mid": echo,
                                "is_echo": True,
                                "text": "AI assistant · hi",
                            },
                        )
                    ],
                }
            ],
        }
    ).encode()
    response = httpx.Response(
        200,
        content=raw,
        headers={
            "x-hub-signature-256": "sha256="
            + hmac.digest(b"synthetic", raw, "sha256").hex()
        },
    )
    task = asyncio.create_task(s.consume(response))
    await asyncio.sleep(0)
    release.set()
    await asyncio.wait_for(asyncio.gather(send, task), 3)
    assert d.stopped == paused and d.takeover == paused
    assert len(calls) == 1
    assert await d.process(msg("next", "hello")) == ("blocked" if paused else "draft")


@pytest.mark.parametrize(
    "change,paused",
    [
        ({}, False),
        ({"text": "AI assistant · other"}, True),
        ({"is_echo": False}, True),
        ({"stamp": 1}, True),
        ({"attachments": [{}]}, True),
        ({"mid": None}, True),
    ],
)
async def test_signed_echo_alias(pilot, monkeypatch, change, paused):  # noqa: F811
    import time

    c, d, calls = pilot
    s = Session()
    s.delivery = d
    await s.bind(d.sender)
    monkeypatch.setattr(ai.cfg, "instagram_account", ACCOUNT)
    monkeypatch.setattr(ai.cfg, "instagram_secret", ai.SecretStr("synthetic"))
    await d.process(msg())
    eid = (await dash(c))["events"][0]["id"]
    assert await d.send(eid, "hi") == "sent"

    async def consume(mid, **kwargs):
        stamp = kwargs.pop("stamp", int(time.time() * 1000))
        message = dict(mid=mid, text="AI assistant · hi", is_echo=True)
        message.update(kwargs)
        item = dict(
            sender={"id": ACCOUNT},
            recipient={"id": "3"},
            timestamp=stamp,
            message=message,
        )
        raw = json.dumps(
            {"object": "instagram", "entry": [{"id": ACCOUNT, "messaging": [item]}]}
        ).encode()
        await s.consume(
            httpx.Response(
                200,
                content=raw,
                headers={
                    "x-hub-signature-256": "sha256="
                    + hmac.digest(b"synthetic", raw, "sha256").hex()
                },
            )
        )

    await consume(**{"mid": "alias", **change})
    assert d.takeover == paused
    if not paused:
        await consume("alias")
        assert not d.stopped
        assert await d.process(msg("next", "hello")) == "draft"
        await consume("different")
        assert d.takeover
    assert len(calls) == 1


@pytest.mark.parametrize(
    "question",
    ["Ela unnav", "Ela unnav ?", "Nuvvu ela unnavu?", "Ela unnaru?", "Baagunnava?"],
)
def test_telugu_direct_answer(question):
    def ok(reply):
        return eligible(
            sample(text=question, language="romanized_telugu", reply=reply), "Lokesh"
        )

    assert ok("Nenu baagunnanu! Nuvvu?")
    assert ok("Bagunnanu, meeru ela unnaru?")
    assert not ok("Ela unnav? Manam vellam, teesukovali? Andaru?")
    assert not ok("nenu bavuna, nuvu ?")
    assert not ok("Bagunnanu! Movie ki veldama?")


@pytest.mark.parametrize(
    "second,expected", [("Baagunnanu! Nuvvu?", "draft"), ("Manam vellam?", "flag")]
)
async def test_repeated_checkin(pilot, monkeypatch, second, expected):  # noqa: F811
    c, d, calls = pilot
    monkeypatch.setattr(ai.cfg, "llm_provider", "nim")

    def make(reply):
        return ai.Result(
            intent="unknown",
            language="romanized_telugu",
            risk_level="low",
            confidence=0.95,
            suggested_action="draft",
            requires_approval=True,
            reply=reply,
        ), 10

    infer = AsyncMock(
        side_effect=[
            make("Bagunnanu!"),
            make("Ela unnav? Manam vellam, teesukovali? Andaru?"),
            make(second),
        ]
    )
    monkeypatch.setattr(policy.nim, "infer", infer)
    await c.post(
        "rules", json={"platforms": ["instagram"], "memory": True, "revision": 1}
    )
    assert await d.process(msg("a", "Ela unnav")) == "draft"
    assert await d.process(msg("b", "Ela unnav")) == expected
    assert infer.await_count == 3
    payload = infer.await_args.args[0]
    assert (
        payload["retry_checkin"]
        and not payload["history"]
        and not payload["unanswered"]
    )
    last = (await dash(c))["events"][0]
    assert last["body"].get("reply") == (second if expected == "draft" else None)
    assert not calls


@pytest.mark.parametrize(
    "answer",
    [
        "Baagunna, mari nuvvu",
        "Nenu bagunnanu 😊",
        "Baagane unnanu! Meeru?",
        "Bavunnanu. Nuvu?",
        "Nenu baaga unnanu.",
    ],
)
def test_common_variants(answer):
    assert eligible(
        sample(text="Ela unnav ?", language="romanized_telugu", reply=answer), "Lokesh"
    )


async def test_chat_pace_and_nim(pilot, monkeypatch, capsys):  # noqa: F811
    import time

    from app import db

    c, d, calls = pilot
    d.chat = d.auto = d.chat_pace = True
    monkeypatch.setattr(policy, "pilot_chat_contact", d.sender)
    monkeypatch.setattr(policy, "pilot_auto_contact", d.sender)
    monkeypatch.setattr(ai.cfg, "llm_provider", "nim")
    monkeypatch.setattr(ai.cfg, "nvidia_api_key", ai.SecretStr("test-nim-secret"))

    def respond(request):
        obj = json.loads(request.content)
        item = json.loads(obj["messages"][1]["content"])
        answer = sample()
        del answer["text"], answer["ig_chat"]
        if item["message"] == "Ela unnav ?":
            answer.update(
                reply="Nenu baaga unnanu. Nuvvu?", language="romanized_telugu"
            )
        return httpx.Response(
            200,
            json=dict(
                model=obj["model"],
                choices=[
                    dict(finish_reason="stop", message=dict(content=json.dumps(answer)))
                ],
                usage=dict(total_tokens=42),
            ),
        )

    monkeypatch.setattr(policy.nim, "transport", httpx.MockTransport(respond))
    await c.post("contacts/instagram:3", json={"mode": "AUTO_REPLY", "revision": 1})
    assert await d.process(msg()) == "sent"
    assert await d.process(msg("2", "hi")) == "draft"
    async with db.engine.begin() as conn:
        row = (
            await conn.execute(db.events.select().where(db.events.c.state == "sent"))
        ).one()
        await conn.execute(
            db.events.update()
            .where(db.events.c.id == row.id)
            .values(body=dict(row.body, ig_attempt=int(time.time()) - 6))
        )
    assert await d.process(msg("3", "Ela unnav ?")) == "sent"
    assert len(calls) == 2
    log = capsys.readouterr().out
    assert log.count("NIM HTTP 200") == 3 and "Cooldown 3s" in log
    assert "test-nim-secret" not in log and "Ela unnav" not in log
