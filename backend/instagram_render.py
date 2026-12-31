"""Render entry point for signed Instagram diagnostics only."""

import os

from instagram_verify import callback_app


def create_app():
    token = os.environ.get("VERIFY_TOKEN", "").strip()
    secret = os.environ.get("META_APP_SECRET", "").strip()
    if len(token) < 24 or not secret or token == secret:
        raise RuntimeError(
            "Configure separate VERIFY_TOKEN (24+ characters) and META_APP_SECRET"
        )
    app = callback_app(token, secret)

    @app.get("/healthz")
    async def health():
        return {"status": "ok", "mode": "probe"}

    return app
