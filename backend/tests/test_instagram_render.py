import hmac

import httpx
import pytest

from instagram_render import create_app
from instagram_verify import PATH


def test_fail_closed(monkeypatch):
    monkeypatch.delenv("META_APP_SECRET", raising=False)
    monkeypatch.setenv("VERIFY_TOKEN", "a" * 32)
    with pytest.raises(RuntimeError):
        create_app()
    monkeypatch.setenv("META_APP_SECRET", "a" * 32)
    with pytest.raises(RuntimeError):
        create_app()


@pytest.mark.asyncio
async def test_render_restart(monkeypatch, capsys):
    token = "t" * 32
    monkeypatch.setenv("VERIFY_TOKEN", token)
    monkeypatch.setenv("META_APP_SECRET", "test-key")
    for _ in range(2):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app()), base_url="http://local"
        ) as c:
            assert (await c.get("/healthz")).json() == {"status": "ok", "mode": "probe"}
            assert (await c.get("/api/v1/dashboard")).status_code == 404
            assert (await c.get(PATH)).status_code == 403
            assert (
                await c.get(
                    PATH,
                    params={
                        "hub.mode": "subscribe",
                        "hub.verify_token": token,
                        "hub.challenge": "0123",
                    },
                )
            ).text == "0123"
            body = b'{"object":"instagram","entry":[{"messaging":[{"message":{"text":"private"}}]}]}'
            signature = hmac.new(b"test-key", body, "sha256").hexdigest()
            assert (await c.post(PATH, content=body)).status_code == 403
            assert (
                await c.post(
                    PATH,
                    content=body,
                    headers={"X-Hub-Signature-256": "sha256=" + signature},
                )
            ).status_code == 200
    output = capsys.readouterr().out
    assert output.count("Incoming message events: 1") == 2
    assert all(s not in output for s in [token, "test-key", "private"])
