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
        assert body["model"] == ai.LIGHTNING and body["max_tokens"] == 256
        calls.append(json.loads(body["messages"][1]["content"]))
        result = ai.mock("em chesthunav", "unknown", "romanized_telugu").model_dump()
        result.update(
            intent="casual", reply=state.get("reply", "Cheppu, enti sangathulu?")
        )
        return httpx.Response(
            state["status"],
            json=dict(
                model=ai.LIGHTNING,
                usage=dict(prompt_tokens=10, completion_tokens=5, total_tokens=15),
                choices=[
                    dict(finish_reason="stop", message=dict(content=json.dumps(result)))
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
    assert res.status_code == 409 or res.json() == {"blocked": True}
    assert len(calls) == int(case in ("rate", "unsafe", "malformed"))
    assert (await c.post("playground/confirm", json=data)).status_code == 409


async def test_local_replacement_has_provenance(lab):
    c, _, calls, state, _ = lab
    state["reply"] = "Count me in!"
    ticket = await prepare(c)
    result = (await c.post("playground/confirm", json=ticket)).json()
    assert result["reason"] and "Count me in" not in result["reply"]
    assert result["metrics"]["total"] == 15 and len(calls) == 1
