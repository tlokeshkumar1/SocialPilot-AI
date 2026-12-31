"""Render entry point for signed Instagram diagnostics and live handoff."""

import os

from instagram_audit import audit
from instagram_link import install
from instagram_verify import PATH, callback_app


def create_app():
    token = os.environ.get("VERIFY_TOKEN", "").strip()
    secret = os.environ.get("META_APP_SECRET", "")
    if len(token) < 24 or not secret.strip() or token == secret.strip():
        raise RuntimeError(
            "Configure separate VERIFY_TOKEN (24+ characters) and META_APP_SECRET"
        )
    instagram_secret = os.environ.get("INSTAGRAM_APP_SECRET", "")
    if instagram_secret and (
        len(instagram_secret.strip()) < 24
        or instagram_secret.strip() in (secret.strip(), token)
    ):
        raise RuntimeError(
            "Use a distinct Instagram signing credential or omit INSTAGRAM_APP_SECRET"
        )
    app_id = os.environ.get("SOCIALPILOT_AUDIT_META_ID", "").strip()
    origin = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
    if app_id and origin:
        print("Meta check " + audit(app_id, secret, origin + PATH), flush=True)
    app = callback_app(token, secret, instagram_secret=instagram_secret)

    install(app, secret)

    @app.middleware("http")
    async def trace_delivery(request, call_next):
        if request.method != "POST" or request.url.path != PATH:
            return await call_next(request)
        try:
            response = await call_next(request)
        except Exception:
            print("Instagram POST interrupted", flush=True)
            raise
        reason = {
            200: "accepted",
            403: getattr(request.state, "signature_failure", "forbidden"),
            400: "invalid_signed_payload",
            413: "body_too_large",
        }.get(response.status_code, "other")
        if reason == "signature_mismatch":
            # Only fixed labels. Never log user-controlled header values.
            encoding = request.headers.get("content-encoding", "identity").lower()
            if encoding not in {"identity", "gzip", "br", "deflate"}:
                encoding = "other"
            media = (
                "json"
                if request.headers.get("content-type", "").split(";")[0].strip().lower()
                == "application/json"
                else "other"
            )
            reason += f" valid_format encoding={encoding} media={media}"
            reason += (
                f" framing={request.state.framing} companion={request.state.companion}"
            )
        if response.status_code == 200:
            reason += f" verified_by={request.state.verified_by}"
        print(f"Instagram POST {response.status_code} {reason}", flush=True)
        return response

    @app.get("/healthz")
    async def health():
        return {"status": "ok", "mode": "probe"}

    return app
