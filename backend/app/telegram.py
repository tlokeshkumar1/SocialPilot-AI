"""Telegram Bot API contract. No network transport can be configured in this build."""

import re
import time

import httpx
from pydantic import SecretStr


class OfflineBot:
    def __init__(self, handler=None):
        self.handler = handler or self.simulate

    @staticmethod
    def simulate(request):
        # Only outbound previews are synthesized. Never manufacture a permission grant.
        if request.url.path.endswith("/sendMessage"):
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})
        return httpx.Response(503)

    async def call(self, method, payload):
        # Direct mock transport avoids HTTPX client logging token-bearing Bot API URLs.
        async with httpx.MockTransport(self.handler) as transport:
            try:
                token = (
                    self._token.get_secret_value()
                    if isinstance(self, ConnectedBot)
                    else "OFFLINE"
                )
                request = httpx.Request(
                    "POST",
                    f"https://api.telegram.org/bot{token}/{method}",
                    json=payload,
                )
                res = await transport.handle_async_request(request)
                data = res.json()
                if res.status_code == 429 and data.get("error_code") == 429:
                    delay = int(data["parameters"]["retry_after"])
                    if 0 < delay <= 86400:
                        return "retry", delay
                if (
                    res.status_code == 200
                    and data.get("ok") is True
                    and (
                        isinstance(data.get("result"), dict)
                        or (method == "setWebhook" and data.get("result") is True)
                    )
                ):
                    return "ok", data["result"]
                if res.status_code in (400, 401, 403):
                    return "denied", None
            except (
                httpx.HTTPError,
                ValueError,
                AttributeError,
                KeyError,
                TypeError,
                OverflowError,
            ):
                pass
            return "uncertain", None

    async def refresh(self, connection):
        status, bot = await self.call("getMe", {})
        if (
            status != "ok"
            or bot.get("is_bot") is not True
            or bot.get("can_connect_to_business") is not True
        ):
            return False
        status, info = await self.call(
            "getBusinessConnection", {"business_connection_id": connection}
        )
        return (
            status == "ok"
            and info.get("id") == connection
            and info.get("is_enabled") is True
            and isinstance(info.get("rights"), dict)
            and info["rights"].get("can_reply") is True
        )

    async def send(self, contact, text, connection):
        platform, chat = contact.split(":", 1)
        if platform not in ("business", "telegram"):
            return "simulated", 0
        if not chat.isdecimal() or not text.strip():
            return "denied", 0
        payload = {"chat_id": int(chat), "text": "[AI draft] " + text}
        if platform == "business":
            payload["business_connection_id"] = connection
        status, result = await self.call("sendMessage", payload)
        if status == "ok":
            if type(result.get("message_id")) is int and result["message_id"] > 0:
                return "simulated", 0
            return "uncertain", 0
        return status, time.time() + result if status == "retry" else 0


bot = OfflineBot()


class ConnectedBot(OfflineBot):
    """Strict contract for a single business connection. Mock HTTP only."""

    def __init__(self, handler, *, token, bot_id, owner_id, chat_id, connection):
        if (
            not all(type(i) is int and i > 0 for i in (bot_id, owner_id, chat_id))
            or owner_id == chat_id
            or not connection
        ):
            raise ValueError("Invalid pinned identities")
        if not re.fullmatch(str(bot_id) + r":[A-Za-z0-9_-]{20,128}", token):
            raise ValueError("Bot identity mismatch")
        self._token = SecretStr(token)
        super().__init__(handler)
        self.bot_id, self.owner_id, self.chat_id, self.connection = (
            bot_id,
            owner_id,
            chat_id,
            connection,
        )

    async def refresh(self, connection):
        if connection != self.connection:
            return False
        status, bot = await self.call("getMe", {})
        if (
            status != "ok"
            or bot.get("id") != self.bot_id
            or bot.get("is_bot") is not True
            or bot.get("can_connect_to_business") is not True
        ):
            return False
        status, info = await self.call(
            "getBusinessConnection", {"business_connection_id": connection}
        )
        return (
            status == "ok"
            and info.get("id") == connection
            and info.get("is_enabled") is True
            and isinstance(info.get("user"), dict)
            and info["user"].get("id") == self.owner_id
            and isinstance(info.get("rights"), dict)
            and info["rights"].get("can_reply") is True
        )

    async def register(self, url, secret):

        if not re.fullmatch(
            r"https://[a-zA-Z0-9.-]+/api/v1/webhooks/telegram", url
        ) or not re.fullmatch(r"[A-Za-z0-9_-]{32,256}", secret):
            return False
        if not await self.refresh(self.connection):
            return False
        status, result = await self.call(
            "setWebhook",
            {
                "url": url,
                "secret_token": secret,
                "allowed_updates": [
                    "business_connection",
                    "business_message",
                    "edited_business_message",
                    "deleted_business_messages",
                ],
                "drop_pending_updates": False,
            },
        )
        if status != "ok" or result is not True:
            return False
        status, info = await self.call("getWebhookInfo", {})
        return status == "ok" and info.get("url") == url

    async def send(self, contact, text, connection):
        if contact != f"business:{self.chat_id}" or not await self.refresh(connection):
            return "denied", 0
        return await super().send(contact, text, connection)
