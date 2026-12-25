"""Provision with python -m app.vault NAME. No HTTP endpoint returns credentials."""

import os
import secrets
import stat
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

names = {
    "nvidia_api_key",
    "telegram_secret",
    "telegram_bot_token",
    "instagram_secret",
    "verify_token",
    "instagram_client_secret",
    "instagram_access_token",
}


def location(name):
    if name not in names:
        raise ValueError("Unknown credential")
    root = Path(os.environ["PILOT_VAULT"]).resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Use external storage")
    key = Path(os.environ["PILOT_MASTER_FILE"]).resolve()
    if key.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Use external key storage")
    if (
        key.is_relative_to(root)
        or key.stat().st_mode & 0o077
        or not stat.S_ISREG(key.stat().st_mode)
    ):
        raise ValueError("Separate private key file required")
    root.mkdir(mode=0o700, exist_ok=True)
    if root.stat().st_mode & 0o077:
        raise ValueError("Private directory required")
    return root / name, AESGCM(key.read_bytes())


def put(name, value):
    if not value.strip():
        raise ValueError("Empty credential")
    path, cipher = location(name)
    nonce = secrets.token_bytes(12)
    temp = path.with_suffix("." + secrets.token_hex(8))
    temp.write_bytes(nonce + cipher.encrypt(nonce, value.encode(), name.encode()))
    temp.replace(path)


def get(name):
    path, cipher = location(name)
    if not path.exists():
        return ""
    raw = path.read_bytes()
    return cipher.decrypt(raw[:12], raw[12:], name.encode()).decode()


if __name__ == "__main__":
    import getpass
    import sys

    put(sys.argv[1], getpass.getpass("Credential: "))
