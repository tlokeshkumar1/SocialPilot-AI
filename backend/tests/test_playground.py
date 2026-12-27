import asyncio
import json
import secrets

import httpx
import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app import ai, db
from playground import Lab
from receive import dashboard

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def lab(monkeypatch, tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///" + str(tmp_path / "lab.db"))
    monkeypatch.setattr(db, "engine", engine)
    calls = []
    state = {"status": 200}

    def provider(req):
        body = json.loads(req.content)
        assert req.url.host == "integrate.api.nvidia.com"
        state["model"] = body["model"]
        assert (
            body["model"] == state.get("expected", ai.LIGHTNING)
            and body["max_tokens"] == 256
        )
        state["system"] = body["messages"][0]["content"]
        calls.append(json.loads(body["messages"][1]["content"]))
        assert "requires_approval" in body["messages"][0]["content"]
        if state.get("timeout"):
            raise httpx.ReadTimeout(key)
        if state.get("network"):
            raise httpx.ConnectError(key)
        if "raw" in state:
            return httpx.Response(200, content=state["raw"])
        if state["status"] != 200:
            return httpx.Response(
                state["status"], headers={"Retry-After": "17"}, json={"error": key}
            )
        result = ai.mock("em chesthunav", "unknown", "romanized_telugu").model_dump()
        result.update(
            intent="casual", reply=state.get("reply", "Cheppu, enti sangathulu?")
        )
        result.update(state.get("reading", {}))
        content = json.dumps(result)
        if state.get("fence"):
            content = "```json\n" + content + "\n```"
        if state.get("invalid"):
            content = "bad JSON " + key
        return httpx.Response(
            state["status"],
            json=dict(
                model=state.get("returned", body["model"]),
                usage=dict(prompt_tokens=10, completion_tokens=5, total_tokens=15),
                choices=[
                    dict(
                        finish_reason=state.get("finish", "stop"),
                        message=dict(content=content),
                    )
                ],
            ),
        )

    key = "nvapi-" + secrets.token_urlsafe()
    runner = Lab(key, httpx.MockTransport(provider))
    runner.live = (
        True  # Exercise live accounting entirely through the fake HTTP transport.
    )
    password = secrets.token_urlsafe()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=dashboard(runner, password)),
        base_url="http://localhost/api/v1/",
    ) as c:
        assert (
            await c.post("playground/prepare", json={"message": "hello"})
        ).status_code in (401, 403)
        login = await c.post("auth/login", json=dict(password=password))
        c.headers["Authorization"] = "Bearer " + login.json()["access"]
        response = await c.get("dashboard")
        assert key not in response.text and not calls
        yield c, runner, calls, state, key
    await engine.dispose()


async def prepare(c):
    response = await c.post(
        "playground/prepare",
        json=dict(
            message="em chesthunav", instructions="short", language="romanized_telugu"
        ),
    )
    return dict(ticket=response.json()["ticket"], approve=True)


async def test_one_shot(lab):
    c, runner, calls, _, key = lab
    data = await prepare(c)
    assert not calls
    assert (
        await c.post("playground/confirm", json=dict(data, approve=False))
    ).is_success
    assert (await c.post("playground/confirm", json=data)).status_code == 409
    data = await prepare(c)
    assert not calls
    assert (
        await c.post("playground/confirm", json=dict(data, message="new"))
    ).status_code == 422
    responses = await asyncio.gather(
        *(c.post("playground/confirm", json=data) for _ in range(2))
    )
    assert sorted(r.status_code for r in responses) == [200, 409]
    response = next(r for r in responses if r.status_code == 200)
    assert key not in response.text and response.json()["metrics"]["total"] == 15
    assert calls == [
        dict(
            message="em chesthunav",
            language="romanized_telugu",
            previous="",
            instructions="short",
        )
    ]
    assert (await runner.snapshot())["playground"]["tokens"] == 15
    for path in ["controlled", "selective/start", "selective/decision", "simulate"]:
        assert (await c.post(path, json={})).status_code in (404, 405)


@pytest.mark.parametrize(
    "case", ["stop", "expired", "budget", "rate", "unsafe", "secret", "malformed"]
)
async def test_guards(lab, case):
    c, r, calls, state, key = lab
    if case == "secret":
        response = await c.post("playground/prepare", json=dict(message=key))
        assert response.status_code == 422 and key not in response.text
        return
    data = await prepare(c)
    if case == "expired":
        r.pending = (data["ticket"], 0, {})
    if case == "stop":
        await c.post("automation/emergency-stop")
    if case == "budget":
        async with db.engine.begin() as conn:
            await conn.execute(
                db.usage.insert().values(id=db.today(), attempts=200, tokens=0)
            )
    if case == "rate":
        state["status"] = 429
    if case == "unsafe":
        state["reply"] = key
    if case == "malformed":
        state["reply"] = 123
    res = await c.post("playground/confirm", json=data)
    assert key not in res.text
    if case in ("expired", "stop"):
        assert res.status_code == 409
    else:
        assert (
            res.json()["blocked"]
            and res.json()["code"]
            == {
                "rate": "RATE_LIMITED",
                "budget": "DAILY_LIMIT",
                "unsafe": "QUALITY_CHECK_FAILED",
                "malformed": "SCHEMA_VALIDATION_FAILED",
            }[case]
        )
        if case == "malformed":
            assert res.json()["field"] == "reply"
    assert len(calls) == int(case in ("rate", "unsafe", "malformed"))
    assert (await c.post("playground/confirm", json=data)).status_code == 409


async def test_original_model_draft_is_flagged_without_template(lab):
    c, _, calls, state, _ = lab
    state["reply"] = "Count me in!"
    ticket = await prepare(c)
    result = (await c.post("playground/confirm", json=ticket)).json()
    assert result["reason"] and result["reply"] == "Count me in!"
    assert result["metrics"]["total"] == 15 and len(calls) == 1


@pytest.mark.parametrize(
    "settings,code",
    [
        ({"status": 401}, "AUTHENTICATION_FAILED"),
        ({"status": 403}, "ACCESS_DENIED"),
        ({"status": 400}, "REQUEST_REJECTED"),
        ({"status": 429}, "RATE_LIMITED"),
        ({"status": 503}, "PROVIDER_ERROR"),
        ({"network": True}, "NETWORK_ERROR"),
        ({"timeout": True}, "API_TIMEOUT"),
        ({"invalid": True}, "INVALID_JSON"),
        ({"raw": "invalid envelope"}, "INVALID_RESPONSE"),
        ({"finish": "length"}, "OUTPUT_TRUNCATED"),
    ],
)
async def test_diagnostics(lab, settings, code):
    c, _, calls, state, key = lab
    state.update(settings)
    res = await c.post("playground/confirm", json=await prepare(c))
    assert res.json()["code"] == code and len(calls) == 1
    assert key not in res.text and "em chesthunav" not in res.text
    if "status" in settings:
        assert res.json()["http"] == settings["status"]
    if code == "RATE_LIMITED":
        assert res.json()["retry_after"] == 17
        again = await c.post("playground/confirm", json=await prepare(c))
        assert again.json()["code"] == "COOLDOWN" and len(calls) == 1


async def test_fenced_json(lab):
    c, _, calls, state, _ = lab
    state["fence"] = True
    result = (await c.post("playground/confirm", json=await prepare(c))).json()
    assert result["metrics"]["total"] == 15 and len(calls) == 1


async def test_owner_facts_are_explicit_and_not_retained(lab):
    c, _, calls, state, _ = lab
    state["reply"] = "Avunu, ippude thinnanu."
    data = dict(message="thinava", owner_facts="Just had lunch.")
    preview = (await c.post("playground/prepare", json=data)).json()
    assert not calls and preview["payload"]["owner_facts"] == data["owner_facts"]
    res = (
        await c.post(
            "playground/confirm", json=dict(ticket=preview["ticket"], approve=True)
        )
    ).json()
    assert (
        res["reply"] == state["reply"]
        and calls[0]["owner_facts"] == data["owner_facts"]
    )
    await c.post("playground/confirm", json=await prepare(c))
    assert "owner_facts" not in calls[1]


@pytest.mark.parametrize(
    "message",
    [
        "thinava",
        "thinava, em chesthunav",
        "em chesthunav? thinava?",
        "thinava em chesthunav",
        "apka pappa kaise hei",
        "idhar aoo",
        "em chesthunav bro",
        "any new plans for tomorrow?",
        "Thinava ra?",
        "thinava bro",
        "kya khana kaiye hai bhai",
        "Khana khaya?",
        "తిన్నావా",
        "Have you eaten yet?",
    ],
)
async def test_dynamic_draft_without_facts(lab, message, monkeypatch):
    from app import conversation

    def forbidden(*args):
        pytest.fail("Playground used a fixed topic or language rule")

    for name in ("topic", "detect", "meal_reading", "prompt"):
        monkeypatch.setattr(conversation, name, forbidden)
    c, _, calls, state, _ = lab
    state["reply"] = "Sample " + secrets.token_hex(4)
    result = (
        await c.post("playground/prepare", json=dict(message=message, owner_facts="  "))
    ).json()
    assert not calls and "owner_facts" not in result["payload"]
    approval = dict(ticket=result["ticket"], approve=True)
    draft = (await c.post("playground/confirm", json=approval)).json()
    assert draft["reply"] == state["reply"]
    assert calls == [result["payload"]] and calls[0]["message"] == message
    assert conversation.playground_prompt("match") in state["system"]
    assert (await c.post("playground/confirm", json=approval)).status_code == 409
    assert len(calls) == 1


@pytest.mark.parametrize(
    "source,message,normalized,meaning",
    [
        ("romanized_telugu", "thinava", "తిన్నావా", "Have you eaten?"),
        ("hinglish", "apka pappa kaise hei", "आपके पापा कैसे हैं", "How is your father?"),
    ],
)
async def test_reading(lab, source, message, normalized, meaning):
    c, _, calls, state, _ = lab
    state["reading"] = dict(normalized=normalized, meaning=meaning, language=source)
    preview = (
        await c.post("playground/prepare", json=dict(source=source, message=message))
    ).json()
    assert not calls
    result = (
        await c.post(
            "playground/confirm", json=dict(ticket=preview["ticket"], approve=True)
        )
    ).json()
    assert result["normalized"] == normalized and result["meaning"] == meaning
    assert calls == [preview["payload"]] and calls[0]["source"] == source
    assert "reconstruct" in state["system"]


@pytest.mark.parametrize("status,code", [(410, "MODEL_GONE"), (200, "MODEL_MISMATCH")])
async def test_unavailable_endpoint(lab, status, code):
    c, _, calls, state, _ = lab
    state.update(status=status, returned="other/model")
    assert (
        await c.post("playground/prepare", json=dict(message="hi", comparison=True))
    ).status_code == 422
    result = (await c.post("playground/confirm", json=await prepare(c))).json()
    assert result["code"] == code and len(calls) == 1
