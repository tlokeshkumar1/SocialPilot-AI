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


@pytest.mark.asyncio
async def test_delivery_diagnostics(monkeypatch, capsys):
    monkeypatch.setenv("VERIFY_TOKEN", "a" * 32)
    monkeypatch.setenv("META_APP_SECRET", "test-key")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()), base_url="http://local"
    ) as c:
        body = b'{"private":"secret-data"}'
        sig = "sha256=" + hmac.new(b"test-key", body, "sha256").hexdigest()
        for header, status in [("", 403), ("bad-signature", 403), (sig, 400)]:
            assert (
                await c.post(
                    PATH + "?x=sensitive",
                    content=body,
                    headers={"X-Hub-Signature-256": header},
                )
            ).status_code == status
        assert (await c.post(PATH, content=b"x" * 1048577)).status_code == 413
    assert capsys.readouterr().out.splitlines() == [
        "Instagram POST 403 signature_missing",
        "Instagram POST 403 signature_scheme",
        "Instagram POST 400 invalid_signed_payload",
        "Instagram POST 413 body_too_large",
    ]


@pytest.mark.asyncio
async def test_raw_signature_formats(monkeypatch, capsys):
    import hashlib

    monkeypatch.setenv("VERIFY_TOKEN", "a" * 32)
    monkeypatch.setenv("META_APP_SECRET", "test-key")
    body = '{"object":"instagram", "entry":[{"changes":[{"field":"messages","value":{"message":{"text":"తెలుగు"}}}]}]}'.encode()
    sig = "sha256=" + hmac.new(b"test-key", body, hashlib.sha256).hexdigest()
    name = "X-Hub-Signature-256"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()), base_url="https://test"
    ) as c:
        for value in (sig, "sha256=" + sig[7:].upper()):
            assert (
                await c.post(PATH, content=body, headers={name: value})
            ).status_code == 200
        for headers in [
            [(name, sig), (name, sig)],
            [(name, sig + "," + sig)],
            [(name, sig[:-1])],
            [(name, "sha256=" + "g" * 64)],
        ]:
            assert (
                await c.post(PATH, content=body, headers=headers)
            ).status_code == 403
        for data in (body + b" ", body.replace(b", ", b",")):
            assert (
                await c.post(
                    PATH,
                    content=data,
                    headers={
                        name: sig,
                        "Content-Type": "application/json",
                        "Content-Encoding": "secret-marker",
                    },
                )
            ).status_code == 403
    out = capsys.readouterr().out
    assert out.count("signature_multiple") == 2
    assert out.count("signature_format") == 2
    assert out.count("signature_mismatch valid_format encoding=other media=json") == 2
    assert out.count("changes-format messages: 1") == 2
    assert all(x not in out for x in (sig, "test-key", "తెలుగు", "secret-marker"))


@pytest.mark.asyncio
async def test_optional_instagram_key_and_chunked_body(monkeypatch, capsys):
    token = "v" * 32
    primary = "m" * 32
    secondary = "i" * 32
    monkeypatch.setenv("META_APP_SECRET", primary)
    monkeypatch.setenv("VERIFY_TOKEN", token)
    body = '{"object":"instagram","entry":[{"messaging":[{"message":{"text":"హలో"}}]}]}'.encode()

    async def chunks():
        for byte in body:
            yield bytes([byte])

    for invalid in (token, primary, " " + "bad"):
        monkeypatch.setenv("INSTAGRAM_APP_SECRET", invalid)
        with pytest.raises(RuntimeError):
            create_app()
    for configured in ("", secondary):
        monkeypatch.setenv("INSTAGRAM_APP_SECRET", configured)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app()), base_url="https://local"
        ) as c:
            for key in [primary, secondary, token, "wrong"]:
                signature = hmac.new(key.encode(), body, "sha256").hexdigest()
                headers = {
                    "X-Hub-Signature-256": "sha256=" + signature,
                    "X-Hub-Signature": "sha1=irrelevant",
                }
                r = await c.post(PATH, headers=headers, content=chunks())
                assert r.status_code == (
                    200 if key == primary or key == configured else 403
                )
                assert (
                    await c.post(PATH, headers=headers, content=body + b" ")
                ).status_code == 403
    logs = capsys.readouterr().out
    assert (
        logs.count("verified_by=meta") == 2 and logs.count("verified_by=instagram") == 1
    )
    assert "framing=complete companion=present" in logs
    assert "framing=unspecified" in logs
    assert all(
        value not in logs
        for value in [primary, secondary, token, "irrelevant", "హలో", signature]
    )
