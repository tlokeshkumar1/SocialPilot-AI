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


@pytest.mark.asyncio
async def test_signed_probe(capsys):
    import hmac

    body = b'{"object":"instagram","entry":[{"messaging":[{"message":{"text":"private"}},{"message":{"is_echo":true}}]}]}'
    headers = {
        "X-Hub-Signature-256": "sha256="
        + hmac.new(b"secret", body, "sha256").hexdigest()
    }
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=callback_app("verify", "secret")),
        base_url="http://test",
    ) as c:
        assert (await c.post(PATH, content=body)).status_code == 403
        assert (
            await c.post(PATH, content=body + b" ", headers=headers)
        ).status_code == 403
        assert (await c.post(PATH, content=b"a" * 1048577)).status_code == 413
        assert (await c.post(PATH, content=body, headers=headers)).status_code == 200
        out = capsys.readouterr().out
        assert "Incoming message events: 1" in out and "private" not in out
