"""Loopback-only selective Telegram runner. No remote requests by default."""

import argparse
import logging
import secrets
import sys
from pathlib import Path

import uvicorn

from app.polling import Halt
from app.safety_check import SafetyCheck
from app.selective import Profile, Selective
from receive import dashboard, hidden


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--safety-check",
        action="store_true",
        help="Read-only Telegram permission checks for five minutes",
    )
    modes.add_argument(
        "--pilot",
        action="store_true",
        help="Real Telegram and NVIDIA, one inference and one reply maximum",
    )
    modes.add_argument(
        "--continuous",
        action="store_true",
        help="Repeated live replies for the existing pinned tester until stopped",
    )
    args = parser.parse_args()
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise Halt("Use a private terminal")
    if not Path("../frontend/dist/index.html").is_file():
        raise Halt("Build the dashboard first and run from backend")
    logging.disable(logging.CRITICAL)
    root = Path.home() / ".socialpilot"
    root.mkdir(mode=0o700, exist_ok=True)
    path = root / (
        "pilot.db"
        if args.pilot or args.safety_check or args.continuous
        else "simulation.db"
    )
    if args.continuous:
        if not path.exists():
            raise Halt("Existing pilot profile required")
        print(
            "Only proceed after verifying emergency stop and permission revocation and restoring the same consenting tester. Repeated polling acknowledges updates. Messages and any enabled history go to NVIDIA. Auto reply can send multiple real replies until stopped."
        )
        if (
            input("Type APPROVE CONTINUOUS PINNED TEST: ")
            != "APPROVE CONTINUOUS PINNED TEST"
        ):
            return
    if args.safety_check:
        if not path.exists():
            raise Halt("Existing pilot profile required")
        print(
            "On login, check Telegram permissions only. No message polling, inference or sending."
        )
        if input("Type APPROVE READ ONLY CHECK: ") != "APPROVE READ ONLY CHECK":
            return
    if args.pilot:
        print(
            "One consenting private chat only. Polling acknowledges updates. One ordinary message and optional history may go to NVIDIA. Auto reply can send one REAL disclosed reply within five minutes."
        )
        if (
            input("After authorization type APPROVE ONE AUTO PILOT: ")
            != "APPROVE ONE AUTO PILOT"
        ):
            return
    secret = hidden("Private profile passphrase (16+ characters, reuse to unlock): ")
    initial = None
    if not path.exists():
        if secret != hidden("Repeat new profile passphrase: "):
            raise Halt("Passphrase mismatch")
        if args.pilot:
            initial = dict(
                live=True,
                owner=int(hidden("Owner ID: ")),
                tester=int(hidden("Single consenting tester ID: ")),
                token=hidden("Bot token: "),
                key=hidden("Fresh dedicated NVIDIA key: "),
            )
            if (
                len(initial["key"]) < 20
                or not initial["key"].isascii()
                or not initial["key"].isprintable()
            ):
                raise Halt("Invalid key")
        else:
            initial = dict(
                live=False,
                owner=11,
                tester=22,
                token="123:" + secrets.token_urlsafe(),
                key=secrets.token_urlsafe(),
            )
    store = Profile(path, secret, initial)
    try:
        receiver = (
            SafetyCheck(store)
            if args.safety_check
            else Selective(
                store, live=args.pilot or args.continuous, continuous=args.continuous
            )
        )
        password = hidden("Temporary dashboard password (12+ characters): ")
        if len(password) < 12 or password == secret:
            raise Halt("Use a separate password")
        print(
            "Open http://127.0.0.1:18946 · check starts on login in safety mode · Ctrl+C closes"
        )
        uvicorn.run(
            dashboard(receiver, password),
            host="127.0.0.1",
            port=18946,
            access_log=False,
            log_config=None,
            proxy_headers=False,
        )
    finally:
        store.conn.close()


if __name__ == "__main__":
    try:
        main()
    except Halt as exc:
        raise SystemExit(str(exc)) from None
    except (Exception, KeyboardInterrupt):
        raise SystemExit(
            "Closed. Check profile passphrase, inputs and other running instances."
        ) from None
