import asyncio
import secrets

import httpx
import pytest
from test_selective import Lab

from app.safety_check import Halt, SafetyCheck
from receive import dashboard


@pytest.mark.asyncio
@pytest.mark.parametrize("event", ["stop", "revoke", "wrong_owner"])
async def test_safety_monitor(tmp_path, event):
    f = Lab(tmp_path / "profile", True)
    try:
        with pytest.raises(Halt):
            SafetyCheck(f.profile, f.transport)
        f.profile.data["connection"] = "alpha"
        monitor = SafetyCheck(f.profile, f.transport)
        password = secrets.token_urlsafe()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=dashboard(monitor, password)),
            base_url="http://localhost/api/v1/",
        ) as c:
            assert (await c.get("dashboard")).status_code in (401, 403)
            assert not f.calls
            auth = (await c.post("auth/login", json=dict(password=password))).json()
            c.headers["Authorization"] = "Bearer " + auth["access"]
            async with asyncio.timeout(2):
                while not monitor.count:
                    await asyncio.sleep(0.01)
            assert (await c.get("dashboard")).json()["selective"]["checks"] == 1
            assert (await c.post("selective/start")).status_code in (404, 405)
            for method in ["sendMessage", "getUpdates"]:
                with pytest.raises(Halt):
                    await monitor._post(f.transport, method, {})
            if event == "stop":
                assert (await c.post("automation/emergency-stop")).status_code == 200
                await asyncio.gather(monitor.task, return_exceptions=True)
                assert len(f.calls) == 3
            else:
                f.connection["rights"]["can_reply"] = False
                if event == "wrong_owner":
                    f.connection["user"]["id"] = 999
                await asyncio.wait_for(monitor.task, 7)
                assert ("Telegram confirmed" in monitor.status) == (event == "revoke")
            assert monitor.stopped and f.profile.data["stop"]
            assert not f.sent and not f.inputs
            assert all(
                name in ("getMe", "getWebhookInfo", "getBusinessConnection")
                for name, _ in f.calls
            )
    finally:
        f.profile.conn.close()
