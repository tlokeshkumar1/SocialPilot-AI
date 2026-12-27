"""Bounded Telegram business inbox. No delivery or inference imports."""

import asyncio
import re
import secrets
import time

import httpx
from pydantic import SecretStr

UPDATES = (
    "business_connection",
    "business_message",
    "edited_business_message",
    "deleted_business_messages",
)
METHODS = {"getMe", "getWebhookInfo", "getBusinessConnection", "getUpdates"}


class Halt(Exception):
    """Messages must be static, safe for local display."""


class Receiver:
    def __init__(self, token, owner, sender, transport=None):
        if not re.fullmatch(r"[1-9][0-9]{0,15}:[A-Za-z0-9_-]{20,256}", token):
            raise Halt("Invalid token format")
        self.bot_id = int(token.split(":")[0])
        if (
            any(type(i) is not int or not 0 < i < 2**52 for i in (owner, sender))
            or len({owner, sender, self.bot_id}) != 3
        ):
            raise Halt("Expected two distinct numeric user IDs")
        self.token = SecretStr(token)
        self.owner, self.sender = owner, sender
        self.transport = transport
        self.connection = None
        self.offset = None
        self.challenge = "PILOT-" + secrets.token_hex(5).upper()
        self.status = "Awaiting dashboard sign-in"
        self.stopped = False
        self.started = None
        self.message = None
        self.mid = None
        self.deleted = set()
        self.seen = set()
        self.task = None

    def stop(self, reason="Stopped"):
        self.stopped = True
        self.message = None
        self.status = reason
        if (
            self.task
            and not self.task.done()
            and self.task is not asyncio.current_task()
        ):
            self.task.cancel()

    async def call(self, client, method, **payload):
        if self.stopped or method not in METHODS:
            raise Halt("Request blocked")
        return await self._post(client, method, payload)

    async def _post(self, client, method, payload):
        if self.stopped:
            raise Halt("Stopped")
        try:
            request = httpx.Request(
                "POST",
                "https://api.telegram.org/bot"
                + self.token.get_secret_value()
                + "/"
                + method,
                json=payload,
                extensions={"timeout": httpx.Timeout(30, connect=5).as_dict()},
            )
            async with asyncio.timeout(35):
                r = await client.handle_async_request(request)
                try:
                    await r.aread()
                finally:
                    await r.aclose()
            if self.stopped:
                raise Halt("Stopped")
            if r.status_code == 409:
                raise Halt("Polling conflict. Check other receivers and webhooks.")
            if r.status_code != 200:
                raise Halt("Telegram refused the request. No retry.")
            data = r.json()
            if data.get("ok") is not True:
                raise Halt("Telegram verification failed")
            return data["result"]
        except (httpx.HTTPError, ValueError, KeyError, AttributeError):
            raise Halt("Telegram request failed. No retry.") from None

    async def check(self, client, cid):
        if (
            not isinstance(cid, str)
            or not cid
            or (self.connection and cid != self.connection)
        ):
            raise Halt("Connection changed")
        info = await self.call(
            client, "getBusinessConnection", business_connection_id=cid
        )
        rights = info.get("rights") or {}
        if (
            info.get("id") != cid
            or info["user"]["id"] != self.owner
            or info.get("is_enabled") is not True
            or rights.get("can_reply") is not True
            or any(
                v and k not in {"can_reply", "can_read_messages"}
                for k, v in rights.items()
            )
        ):
            raise Halt("Owner, connection or permissions did not match")
        self.connection = cid

    async def preflight(self, client):
        bot = await self.call(client, "getMe")
        if (
            bot.get("id") != self.bot_id
            or bot.get("username", "").lower() != "lokeshsocialpilotbot"
            or bot.get("is_bot") is not True
            or bot.get("can_connect_to_business") is not True
        ):
            raise Halt("Unexpected bot identity or Secretary Mode disabled")
        hook = await self.call(client, "getWebhookInfo")
        if hook.get("url") != "":
            raise Halt("Existing or unknown webhook. No changes made.")
        self.started = int(time.time())
        self.status = "Ready for test · connection verification pending"

    async def handle(self, client, u):
        if self.stopped:
            return
        try:
            if "business_message" in u:
                m = u["business_message"]
                print("Diagnostic: business message", flush=True)
                print("Diagnostic: chat match", (m.get("chat") or {}).get("type") == "private" and (m.get("chat") or {}).get("id") == self.sender, flush=True)
                print("Diagnostic: sender match", (m.get("from") or {}).get("id") == self.sender, flush=True)
                print("Diagnostic: non-bot sender", not (m.get("from") or {}).get("is_bot") and not m.get("sender_business_bot") and not m.get("via_bot"), flush=True)
                print("Diagnostic: connection match", not self.connection or m.get("business_connection_id") == self.connection, flush=True)
                print("Diagnostic: fresh", self.started is not None and m.get("date", 0) >= self.started, "phrase match", m.get("text") == self.challenge, flush=True)
            elif "business_connection" in u:
                print("Diagnostic: connection owner match", (u["business_connection"].get("user") or {}).get("id") == self.owner, flush=True)
        except Exception:
            pass        
        change = u.get("business_connection")
        if change:
            if change["user"]["id"] != self.owner:
                return
            if self.connection and change["id"] != self.connection:
                raise Halt("Connection changed")
            if not change.get("is_enabled") or not (change.get("rights") or {}).get(
                "can_reply"
            ):
                raise Halt("Business permission revoked")
            await self.check(client, change["id"])
            if self.mid is None:
                self.status = "Ready for test · connection verified"
            return
        kind = next((k for k in UPDATES[1:] if k in u), None)
        if not kind:
            return
        msg = u[kind]
        chat = msg["chat"]
        if chat.get("type") != "private" or chat.get("id") != self.sender:
            return
        cid = msg.get("business_connection_id")
        if self.connection and cid != self.connection:
            return
        if kind == "deleted_business_messages":
            if self.connection is None:
                await self.check(client, cid)
            self.deleted.update(msg["message_ids"])
            if self.mid in self.deleted:
                self.message = None
                self.status = "Test message deleted"
            return
        sender = msg.get("from") or {}
        if (
            sender.get("id") != self.sender
            or sender.get("is_bot")
            or msg.get("sender_business_bot")
            or msg.get("via_bot")
        ):
            return
        mid = msg["message_id"]
        if mid in self.deleted:
            return
        if kind == "edited_business_message":
            if mid == self.mid:
                self.message = None
                self.status = "Test message edited · previous content removed"
            else:
                self.deleted.add(mid)
            return
        if (
            self.mid is not None
            or msg.get("date", 0) < self.started
            or msg.get("text") != self.challenge
        ):
            return
        await self.check(client, cid)
        if self.stopped:
            return
        self.mid = mid
        self.message = {
            "id": "test",
            "state": "received",
            "contact": "Consenting test contact",
            "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "body": {"text": self.challenge, "intent": "Telegram test"},
        }
        self.status = "One test message received · receive only"

    async def poll(self, client):
        args = dict(timeout=20, limit=50, allowed_updates=list(UPDATES))
        if self.offset is not None:
            args["offset"] = self.offset
        updates = await self.call(client, "getUpdates", **args)
        if not isinstance(updates, list):
            raise Halt("Invalid update response")
        print("Diagnostic: updates returned", len(updates), flush=True)
        for u in updates:
            uid = u["update_id"]
            if type(uid) is not int or uid < 0:
                raise Halt("Invalid update ID")
            if uid in self.seen:
                continue
            await self.handle(client, u)
            self.seen.add(uid)
            self.offset = max(self.offset or 0, uid + 1)
        if self.connection:
            await self.check(client, self.connection)

    async def run(self):
        try:
            async with (
                asyncio.timeout(300),
                (
                    self.transport
                    or httpx.AsyncHTTPTransport(trust_env=False, retries=0)
                ) as client,
            ):
                await self.preflight(client)
                for _ in range(40):
                    if self.stopped:
                        return
                    await self.poll(client)
                self.stop("Polling limit reached")
        except asyncio.CancelledError:
            raise
        except Halt as exc:
            self.stop(str(exc))
        except TimeoutError:
            self.stop("Five-minute session ended")
        except Exception:
            self.stop("Receiver stopped safely. No retry.")
