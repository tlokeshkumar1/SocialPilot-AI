"""Single-worker, live-only handoff. No replay buffer or external storage."""

import asyncio
import hmac
import re
import secrets
import time

from fastapi import HTTPException, Request, Response

PATH = "/api/v1/instagram/listen"
ORIGIN = "https://socialpilot-instagram-probe-60q9.onrender.com"
ACCOUNT = "17841442760590880"


def proof(secret):
    challenge = f"{int(time.time())}.{secrets.token_hex(16)}"
    return challenge + "." + sign(secret, challenge)


def sign(secret, challenge):
    return hmac.digest(
        secret.encode(),
        ("SocialPilot live listener v1\n" + challenge).encode(),
        "sha256",
    ).hex()


def install(app, secret):
    used = {}
    waiting = None

    @app.post(PATH)
    async def listen(request: Request):
        nonlocal waiting
        value = request.headers.get("x-pilot-proof", "")
        if not re.fullmatch(r"[0-9]{10}\.[0-9a-f]{32}\.[0-9a-f]{64}", value):
            raise HTTPException(403)
        challenge, mac = value.rsplit(".", 1)
        now = time.time()
        if (
            abs(now - int(value[:10])) > 60
            or challenge in used
            or not hmac.compare_digest(sign(secret, challenge), mac)
        ):
            raise HTTPException(403)
        for key in list(used):
            if used[key] < now:
                del used[key]
        if len(used) >= 512:
            raise HTTPException(429)
        used[challenge] = now + 125
        if waiting is not None:
            raise HTTPException(409)
        waiting = asyncio.get_running_loop().create_future()
        try:
            raw, signature = await asyncio.wait_for(waiting, 20)
            return Response(
                raw,
                media_type="application/json",
                headers={"X-Hub-Signature-256": signature, "Cache-Control": "no-store"},
            )
        except asyncio.TimeoutError:
            return Response(status_code=204)
        finally:
            waiting = None

    def deliver(raw, signature):
        if waiting is not None and not waiting.done():
            waiting.set_result((raw, signature))

    app.state.live_delivery = deliver
