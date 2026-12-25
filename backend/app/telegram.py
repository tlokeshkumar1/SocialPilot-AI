"""Telegram Bot API contract. No network transport can be configured in this build."""

import time

import httpx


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
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(self.handler), trust_env=False
        ) as client:
            try:
                res = await client.post(
                    "https://telegram.invalid/botOFFLINE/" + method, json=payload
                )
                data = res.json()
                if res.status_code == 429 and data.get("error_code") == 429:
                    delay = int(data["parameters"]["retry_after"])
                    if 0 < delay <= 86400:
                        return "retry", delay
                if (
                    res.status_code == 200
                    and data.get("ok") is True
                    and isinstance(data.get("result"), dict)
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
