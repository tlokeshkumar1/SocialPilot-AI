import asyncio
import hmac
import json
import time

import httpx
from test_app import api, dash  # noqa: F401

from app import ai
from instagram_link import ACCOUNT, PATH, proof
from instagram_pilot import Session
from instagram_render import create_app
from instagram_verify import PATH as HOOK


async def test_bridge(api, monkeypatch, capsys):  # noqa: F811
    secret = "synthetic-only-key"
    monkeypatch.setenv("META_APP_SECRET", secret)
    monkeypatch.setenv("VERIFY_TOKEN", "v" * 32)
    monkeypatch.delenv("SOCIALPILOT_AUDIT_META_ID", raising=False)
    monkeypatch.setattr(ai.cfg, "instagram_secret", ai.SecretStr(secret))
    monkeypatch.setattr(ai.cfg, "instagram_account", ACCOUNT)
    session = Session()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()), base_url="https://test"
    ) as c:
        assert (await c.post(PATH)).status_code == 403
        assert (
            await c.post(PATH, headers={"X-Pilot-Proof": proof("wrong")})
        ).status_code == 403

        async def deliver(mid, body, sender="3"):
            headers = {"X-Pilot-Proof": proof(secret)}
            task = asyncio.create_task(c.post(PATH, headers=headers))
            await asyncio.sleep(0.025)
            assert (await c.post(PATH, headers=headers)).status_code == 403
            assert (
                await c.post(PATH, headers={"X-Pilot-Proof": proof(secret)})
            ).status_code == 409
            item = dict(
                sender=dict(id=sender),
                recipient=dict(id=ACCOUNT),
                timestamp=int(time.time() * 1000),
                message=dict(mid=mid, text=body),
            )
            raw = json.dumps(
                dict(object="instagram", entry=[dict(id=ACCOUNT, messaging=[item])])
            ).encode()
            assert (await c.post(HOOK, content=raw)).status_code == 403
            signature = "sha256=" + hmac.digest(secret.encode(), raw, "sha256").hex()
            assert (
                await c.post(
                    HOOK, content=raw, headers={"x-hub-signature-256": signature}
                )
            ).status_code == 200
            result = await asyncio.wait_for(task, 2)
            assert (
                result.content == raw and result.headers["cache-control"] == "no-store"
            )
            await session.consume(result)

        await deliver("1", session.code)
        assert session.sender == "instagram:3"
        await deliver("2", "private hello")
        assert not (await dash(api))["events"]
        await api.post("rules", json={"platforms": ["instagram"], "memory": True})
        for key in ["3", "4"]:
            await api.post("contacts/instagram:" + key, json={"mode": "DRAFT_ONLY"})
        await deliver("3", "private hello", "4")
        await deliver("4", "hi")
        await deliver("4", "hi")
        events = (await dash(api))["events"]
        assert len(events) == 1 and events[0]["state"] == "draft"
        assert (
            await api.post("approvals/" + events[0]["id"], json={"action": "approve"})
        ).status_code == 200
        assert (await dash(api))["events"][0]["state"] == "approved"
        await api.post("automation/emergency-stop")
        await deliver("5", "hello")
        assert len((await dash(api))["events"]) == 1
        output = capsys.readouterr().out
        assert secret not in output and "private hello" not in output
