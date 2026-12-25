import hashlib
import hmac
import json

from fastapi import HTTPException
from pydantic import BaseModel, Field

from .ai import cfg


class Connection(BaseModel):
    connection: str
    reply: bool
    update: int


class Incoming(BaseModel):
    event: str = Field(pattern=r"^[\w.:-]{1,160}$")
    contact: str = Field(
        pattern=r"^(demo|telegram|business|instagram):[a-zA-Z0-9_-]{1,80}$"
    )
    text: str = Field(min_length=1, max_length=4000)


def verify(secret, provided):
    if (
        not isinstance(provided, str)
        or not secret
        or not hmac.compare_digest(secret.encode(), provided.encode())
    ):
        raise HTTPException(403)


def parse(platform, raw, h):
    if platform == "whatsapp":
        raise HTTPException(403)
    if platform == "telegram":
        verify(
            cfg.telegram_secret.get_secret_value(),
            h.get("x-telegram-bot-api-secret-token", ""),
        )
        obj = json.loads(raw)
        if "business_connection" in obj:
            event = obj["business_connection"]
            verify(cfg.telegram_business_id, event["id"])
            return [
                Connection(
                    connection=event["id"],
                    reply=event.get("is_enabled") is True
                    and (event.get("rights") or {}).get("can_reply") is True,
                    update=obj["update_id"],
                )
            ]
        msg = obj.get("business_message") or obj.get("message")
        if (
            not msg
            or "text" not in msg
            or msg["from"].get("is_bot")
            or msg["chat"]["type"] != "private"
        ):
            return []
        if msg["chat"]["id"] != msg["from"]["id"]:
            return []
        kind = "telegram"
        if "business_message" in obj:
            verify(cfg.telegram_business_id, msg["business_connection_id"])
            kind = "business"
        return [
            Incoming(
                event=str(obj["update_id"]),
                contact=f"{kind}:{msg['chat']['id']}",
                text=msg["text"],
            )
        ]
    if platform != "instagram":
        raise HTTPException(404)
    key = cfg.instagram_secret.get_secret_value()
    if not key:
        raise HTTPException(403)
    verify(
        "sha256=" + hmac.new(key.encode(), raw, hashlib.sha256).hexdigest(),
        h.get("x-hub-signature-256", ""),
    )
    obj = json.loads(raw)
    if obj["object"] != "instagram":
        raise ValueError
    result = []
    for entry in obj["entry"]:
        verify(cfg.instagram_account, entry["id"])
        for m in entry.get("messaging", []):
            msg = m.get("message", {})
            if msg.get("is_echo") or not msg.get("text"):
                continue
            verify(cfg.instagram_account, m["recipient"]["id"])
            result.append(
                Incoming(
                    event=msg["mid"],
                    contact="instagram:" + m["sender"]["id"],
                    text=msg["text"],
                )
            )
    return result
