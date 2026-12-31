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


def callback_app(token, signing_secret=None):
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

        @app.post(PATH)
        async def receive(request: Request):
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > 1048576:
                    raise HTTPException(413)
                body.extend(chunk)
            expected = (
                "sha256="
                + hmac.new(signing_secret.encode(), body, "sha256").hexdigest()
            )
            if not hmac.compare_digest(
                expected.encode(),
                request.headers.get("x-hub-signature-256", "").encode(),
            ):
                raise HTTPException(403)
            try:
                event = json.loads(body)
                if event.get("object") != "instagram" or not isinstance(
                    event.get("entry"), list
                ):
                    raise ValueError
                count = sum(
                    1
                    for entry in event["entry"]
                    for item in entry.get("messaging", [])
                    if isinstance(item.get("message"), dict)
                    and not item["message"].get("is_echo")
                    and not item["message"].get("is_self")
                )
            except (ValueError, TypeError, AttributeError, RecursionError):
                raise HTTPException(400) from None
            print(
                f"Signed Instagram event received. Incoming message events: {count}",
                flush=True,
            )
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
        secret = getpass.getpass("Meta App Secret (hidden, local only): ").strip()
        if not secret:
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
