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


class Withdrawal(BaseModel):
    contact: str
    ids: list[int]


class Incoming(BaseModel):
    source_id: int = 0
    sent_at: int = 0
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


def parse(platform, raw, h, *, owner_events=None):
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
        # Never draft from an edited message without a fresh owner review.
        changed = obj.get("deleted_business_messages") or obj.get(
            "edited_business_message"
        )
        if changed:
            verify(cfg.telegram_business_id, changed["business_connection_id"])
            chat = changed["chat"]
            if chat["type"] != "private":
                return []
            ids = (
                changed["message_ids"]
                if "message_ids" in changed
                else [changed["message_id"]]
            )
            return [Withdrawal(contact=f"business:{chat['id']}", ids=ids)]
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
        if msg.get("sender_business_bot") or msg.get("via_bot"):
            return []
        if "business_connection_id" in msg and "business_message" not in obj:
            return []
        kind = "telegram"
        if "business_message" in obj:
            verify(cfg.telegram_business_id, msg["business_connection_id"])
            kind = "business"
        return [
            Incoming(
                event=str(obj["update_id"]),
                sent_at=msg.get("date", 0),
                source_id=msg.get("message_id", 0),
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
            if (
                owner_events is not None
                and msg
                and m.get("sender", {}).get("id") == cfg.instagram_account
            ):
                owner_events.append(
                    (m.get("recipient", {}).get("id"), msg, m.get("timestamp"))
                )
                continue
            if any(
                msg.get(k)
                for k in (
                    "is_echo",
                    "is_self",
                    "is_deleted",
                    "is_unsupported",
                    "attachments",
                )
            ) or not msg.get("text"):
                continue
            sender = m["sender"]["id"]
            stamp = m.get("timestamp")
            mid = msg.get("mid")
            if (
                not isinstance(sender, str)
                or not sender.isascii()
                or not sender.isdecimal()
                or sender == cfg.instagram_account
                or type(stamp) is not int
                or stamp <= 0
                or not isinstance(mid, str)
                or not 1 <= len(mid) <= 1024
            ):
                continue
            verify(cfg.instagram_account, m["recipient"]["id"])
            result.append(
                Incoming(
                    event=hashlib.sha256(mid.encode()).hexdigest(),
                    sent_at=stamp // 1000,
                    contact="instagram:" + m["sender"]["id"],
                    text=msg["text"],
                )
            )
    return result
