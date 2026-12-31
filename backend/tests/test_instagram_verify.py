from types import SimpleNamespace

import httpx
import pytest

from instagram_verify import PATH, callback_app, show_url


@pytest.mark.asyncio
async def test_verification_only():
    transport = httpx.ASGITransport(app=callback_app("sample"))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        q = {
            "hub.verify_token": "sample",
            "hub.mode": "subscribe",
            "hub.challenge": "00123",
        }
        r = await c.get(PATH, params=q)
        assert r.status_code == 200 and r.text == "00123"
        for key, status in [
            ("hub.mode", 400),
            ("hub.challenge", 400),
            ("hub.verify_token", 403),
        ]:
            assert (await c.get(PATH, params={**q, key: ""})).status_code == status
        assert (await c.post(PATH)).status_code == 405
        for path in [
            "/api/v1/dashboard",
            "/docs",
            "/openapi.json",
            "/api/v1/webhooks/telegram",
        ]:
            assert (await c.get(path)).status_code == 404


def test_tunnel_url(capsys):
    server = SimpleNamespace(should_exit=False)
    show_url(
        SimpleNamespace(
            stdout=["private log", "INF | https://test-123.trycloudflare.com |"]
        ),
        "sample",
        server,
    )
    output = capsys.readouterr().out
    assert "https://test-123.trycloudflare.com" + PATH in output
    assert "private log" not in output and server.should_exit
