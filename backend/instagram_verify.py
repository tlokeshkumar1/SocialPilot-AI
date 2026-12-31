"""Temporary Meta callback verification only. No app credentials or DM handling."""

import hmac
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


def callback_app(token):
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
    token = secrets.token_urlsafe(32)
    server = uvicorn.Server(
        uvicorn.Config(
            callback_app(token),
            access_log=False,
            log_level="warning",
            proxy_headers=False,
        )
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        print("Starting verification-only tunnel...", flush=True)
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
