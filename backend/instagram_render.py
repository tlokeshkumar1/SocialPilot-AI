"""Render entry point for signed Instagram diagnostics only."""

import os

from instagram_verify import PATH, callback_app


def create_app():
    token = os.environ.get("VERIFY_TOKEN", "").strip()
    secret = os.environ.get("META_APP_SECRET", "").strip()
    if len(token) < 24 or not secret or token == secret:
        raise RuntimeError(
            "Configure separate VERIFY_TOKEN (24+ characters) and META_APP_SECRET"
        )
    app = callback_app(token, secret)

    @app.middleware("http")
    async def trace_delivery(request, call_next):
        if request.method != "POST" or request.url.path != PATH:
            return await call_next(request)
        signed = bool(request.headers.get("x-hub-signature-256"))
        try:
            response = await call_next(request)
        except Exception:
            print("Instagram POST interrupted", flush=True)
            raise
        reason = {
            200: "accepted",
            403: "signature_mismatch" if signed else "signature_missing",
            400: "invalid_signed_payload",
            413: "body_too_large",
        }.get(response.status_code, "other")
        print(f"Instagram POST {response.status_code} {reason}", flush=True)
        return response

    @app.get("/healthz")
    async def health():
        return {"status": "ok", "mode": "probe"}

    return app
