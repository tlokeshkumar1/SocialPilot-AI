"""Read-only Telegram permission monitor for an existing pinned pilot."""

import asyncio

import httpx

from .polling import Halt, Receiver


class SafetyCheck(Receiver):
    def __init__(self, store, transport=None):
        s = store.data
        if not s["live"] or not s["connection"] or s["uncertain"]:
            raise Halt("Requires a pinned pilot connection with no uncertain sends")
        super().__init__(s["token"], s["owner"], s["tester"], transport)
        self.connection = s["connection"]
        self.count = 0
        self.store = store
        s["stop"] = True
        store.save()

    def stop(self, reason="Stopped"):
        if not self.stopped:
            super().stop(reason)
            self.store.data["stop"] = True
            self.store.save()

    async def _post(self, client, method, payload):
        if method not in {"getMe", "getWebhookInfo", "getBusinessConnection"}:
            raise Halt("Read-only check")
        result = await super()._post(client, method, payload)
        if (
            method == "getBusinessConnection"
            and self.count
            and result.get("id") == self.connection
            and result.get("user", {}).get("id") == self.owner
        ):
            if (
                result.get("is_enabled") is False
                or (result.get("rights") or {}).get("can_reply") is False
            ):
                raise Halt(
                    "Stopped · Telegram confirmed connection disabled or reply permission revoked"
                )
        return result

    async def run(self):
        try:
            async with (
                asyncio.timeout(300),
                self.transport
                or httpx.AsyncHTTPTransport(trust_env=False, retries=0) as client,
            ):
                await self.preflight(client)
                while not self.stopped:
                    await self.check(client, self.connection)
                    self.count += 1
                    self.status = "Reply permission verified"
                    await asyncio.sleep(5)
        except Halt as exc:
            self.stop(
                "Stopped · " + str(exc)
                if not str(exc).startswith("Stopped")
                else str(exc)
            )
        except TimeoutError:
            self.stop("Stopped · check expired")
        except Exception:
            self.stop("Stopped · verification unavailable")
        finally:
            self.stop()

    async def snapshot(self):
        return dict(
            receiver=self.status,
            selective=dict(
                safety=True,
                checks=self.count,
                live=True,
                stopped=self.stopped,
                rules={},
                tester="",
            ),
            contacts=[],
            events=[],
            usage=[],
            rules=dict(stop=True, timezone="Asia/Kolkata"),
        )
