"""Temporary Meta callback verification and optional signed event diagnostics."""

import argparse
import getpass
import hmac
import json
import re
import secrets
import shutil
import socket
import subprocess
import threading

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse

PATH = "/api/v1/webhooks/instagram"


def incoming(item):
    message = item.get("message")
    return isinstance(message, dict) and not (
        message.get("is_echo") or message.get("is_self")
    )


def callback_app(token, signing_secret=None, *, instagram_secret=None):
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    @app.get(PATH)
    async def challenge(request: Request):
        query = request.query_params
        supplied = query.get("hub.verify_token", "")
        if not token or not hmac.compare_digest(supplied.encode(), token.encode()):
            raise HTTPException(403)
        value = query.get("hub.challenge", "")
        if query.get("hub.mode") != "subscribe" or not 1 <= len(value) <= 512:
            raise HTTPException(400)
        print(
            "Verification challenge accepted. Check Meta for confirmation.", flush=True
        )
        return PlainTextResponse(value, headers={"Cache-Control": "no-store"})

    if signing_secret:
        # Only keys provided by the operator for this Instagram integration.
        keys = {"meta": signing_secret.encode()}
        if instagram_secret:
            keys["instagram"] = instagram_secret.encode()

        @app.post(PATH)
        async def receive(request: Request):
            checks = {
                source: hmac.new(key, digestmod="sha256")
                for source, key in keys.items()
            }
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > 1048576:
                    raise HTTPException(413)
                for check in checks.values():
                    check.update(chunk)
                body.extend(chunk)
            length = request.headers.get("content-length")
            request.state.framing = (
                "unspecified"
                if length is None
                else "complete"
                if length == str(len(body))
                else "length_mismatch"
            )
            request.state.companion = (
                "present" if request.headers.get("x-hub-signature") else "absent"
            )
            values = request.headers.getlist("x-hub-signature-256")
            if not values or values == [""]:
                failure = "signature_missing"
            elif len(values) != 1 or "," in values[0]:
                failure = "signature_multiple"
            elif not values[0].startswith("sha256="):
                failure = "signature_scheme"
            elif not re.fullmatch(r"sha256=[0-9a-fA-F]{64}", values[0]):
                failure = "signature_format"
            else:
                supplied = bytes.fromhex(values[0][7:])
                matches = [
                    source
                    for source, check in checks.items()
                    if hmac.compare_digest(check.digest(), supplied)
                ]
                failure = None if matches else "signature_mismatch"
                if matches:
                    request.state.verified_by = matches[0]
            if failure:
                request.state.signature_failure = failure
                raise HTTPException(403)
            try:
                event = json.loads(body)
                if event.get("object") != "instagram" or not isinstance(
                    event.get("entry"), list
                ):
                    raise ValueError
                count = 0
                changes = 0
                outgoing = False
                for entry in event["entry"]:
                    for item in entry.get("messaging", []):
                        if item.get("message") and item.get("sender", {}).get(
                            "id"
                        ) == entry.get("id"):
                            outgoing = True
                        if incoming(item):
                            count += 1
                    for change in entry.get("changes", []):
                        if change.get("field") == "messages" and incoming(
                            change.get("value", {})
                        ):
                            changes += 1
                if changes:
                    print(
                        f"Signed Instagram changes-format messages: {changes}",
                        flush=True,
                    )
            except (ValueError, TypeError, AttributeError, RecursionError):
                raise HTTPException(400) from None
            print(
                f"Signed Instagram event received. Incoming message events: {count}",
                flush=True,
            )
            deliver = getattr(app.state, "live_delivery", None)
            if (count or outgoing) and deliver and request.state.verified_by == "meta":
                deliver(bytes(body), values[0])
            return PlainTextResponse("OK")

    return app


def show_url(process, token, server):
    found = False
    for line in process.stdout:
        match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com\b", line)
        if match and not found:
            found = True
            print("Callback URL:", match[0] + PATH, flush=True)
            print("Verify token (private):", token, flush=True)
            print("Keep this window open. Ctrl+C stops the tunnel.", flush=True)
    if not server.should_exit:
        print("Tunnel closed. Check cloudflared and your network.", flush=True)
        server.should_exit = True


def main():
    exe = shutil.which("cloudflared")
    if not exe:
        raise SystemExit("Install cloudflared and reopen PowerShell, then retry.")
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--probe",
        action="store_true",
        help="Count signed Instagram webhook events without saving or replying",
    )
    args = parser.parse_args()
    secret = None
    if args.probe:
        secret = getpass.getpass("Meta App Secret (hidden, local only): ")
        if not secret.strip():
            raise SystemExit("Missing signing secret")
    token = secrets.token_urlsafe(32)
    server = uvicorn.Server(
        uvicorn.Config(
            callback_app(token, secret),
            access_log=False,
            log_level="warning",
            proxy_headers=False,
        )
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        print(
            "Starting signed event probe..."
            if secret
            else "Starting verification-only tunnel...",
            flush=True,
        )
        with subprocess.Popen(
            [exe, "tunnel", "--url", f"http://127.0.0.1:{port}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        ) as process:
            try:
                threading.Thread(
                    target=show_url, args=(process, token, server), daemon=True
                ).start()
                server.run(sockets=[sock])
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
