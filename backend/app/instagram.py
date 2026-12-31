"""Instagram Login with opt-in receive-only transport."""

import asyncio

import httpx
from fastapi import HTTPException

from . import vault
from .ai import cfg as settings

SCOPES = {"instagram_business_basic", "instagram_business_manage_messages"}


class Instagram:
    mode = "mock"

    def __init__(self, handler=None):
        self.transport = httpx.MockTransport(
            handler or (lambda request: httpx.Response(503))
        )

    async def call(self, method, url, **kwargs):
        try:
            async with self.transport as transport:
                response = await transport.handle_async_request(
                    httpx.Request(method, url, **kwargs)
                )
                data = response.json()
                if (
                    response.status_code == 200
                    and isinstance(data, dict)
                    and "error" not in data
                ):
                    return data
        except (ValueError, httpx.HTTPError):
            pass
        raise HTTPException(502, "Instagram request failed")

    async def validate(self, token, expected):
        headers = {"Authorization": "Bearer " + token}
        me = await self.call(
            "GET",
            "https://graph.instagram.com/me",
            headers=headers,
            params={"fields": "user_id,account_type"},
        )
        if (
            not expected
            or str(me.get("user_id")) != expected
            or me.get("account_type") not in {"BUSINESS", "MEDIA_CREATOR", "CREATOR"}
        ):
            raise HTTPException(403)
        permissions = await self.call(
            "GET", "https://graph.instagram.com/me/permissions", headers=headers
        )
        if not SCOPES.issubset(
            {
                x.get("permission")
                for x in permissions.get("data", [])
                if x.get("status") == "granted"
            }
        ):
            raise HTTPException(403)
        vault.put("instagram_access_token", token)

    async def exchange(self, code, cfg):
        secret = vault.get("instagram_client_secret")
        if not secret or not code:
            raise HTTPException(409)
        data = await self.call(
            "POST",
            "https://api.instagram.com/oauth/access_token",
            data=dict(
                client_id=cfg.instagram_app_id,
                client_secret=secret,
                grant_type="authorization_code",
                redirect_uri=cfg.instagram_redirect,
                code=code,
            ),
        )
        if (
            not data.get("access_token")
            or str(data.get("user_id")) != cfg.instagram_account
        ):
            raise HTTPException(403)
        long = await self.call(
            "GET",
            "https://graph.instagram.com/access_token",
            params=dict(
                grant_type="ig_exchange_token",
                client_secret=secret,
                access_token=data["access_token"],
            ),
        )
        await self.persist(long, cfg)

    async def persist(self, obj, cfg):
        token = obj.get("access_token")
        if (
            not isinstance(token, str)
            or not token
            or type(obj.get("expires_in")) is not int
            or obj["expires_in"] <= 0
        ):
            raise HTTPException(502)
        await self.validate(token, cfg.instagram_account)

    async def renew(self, cfg):
        token = vault.get("instagram_access_token")
        if not token:
            raise HTTPException(409)
        data = await self.call(
            "GET",
            "https://graph.instagram.com/refresh_access_token",
            params={"grant_type": "ig_refresh_token", "access_token": token},
        )
        await self.persist(data, cfg)

    async def revoke(self):
        token = vault.get("instagram_access_token")
        if not token:
            raise HTTPException(409)
        data = await self.call(
            "DELETE",
            "https://graph.instagram.com/me/permissions",
            headers={"Authorization": "Bearer " + token},
        )
        if data.get("success") is not True:
            raise HTTPException(502)
        vault.location("instagram_access_token")[0].unlink()

    async def subscribe(self, cfg):
        token = vault.get("instagram_access_token")
        if (
            not token
            or not cfg.instagram_account.isdecimal()
            or not cfg.instagram_graph_version
        ):
            raise HTTPException(409)
        await self.validate(token, cfg.instagram_account)
        result = await self.call(
            "POST",
            f"https://graph.instagram.com/{cfg.instagram_graph_version}/{cfg.instagram_account}/subscribed_apps",
            headers={"Authorization": "Bearer " + token},
            data={"subscribed_fields": "messages"},
        )
        if result.get("success") is not True:
            raise HTTPException(502)


class ReceiveOnly(Instagram):
    mode = "receive_only"

    def __init__(self, factory=httpx.AsyncHTTPTransport):
        self.factory = factory

    async def call(self, method, url, **kwargs):
        # Use a direct transport to avoid request URL logging for token exchanges.
        try:
            async with asyncio.timeout(12), self.factory() as transport:
                response = await transport.handle_async_request(
                    httpx.Request(method, url, **kwargs)
                )
                try:
                    await response.aread()
                    data = response.json()
                    if (
                        response.status_code == 200
                        and isinstance(data, dict)
                        and "error" not in data
                    ):
                        return data
                finally:
                    await response.aclose()
        except (TimeoutError, ValueError, httpx.HTTPError):
            pass
        raise HTTPException(502, "Instagram request failed")


def configured(cfg):
    if not cfg.instagram_receive_only:
        return Instagram()
    if not (
        cfg.instagram_app_id.isascii()
        and cfg.instagram_app_id.isdecimal()
        and cfg.instagram_account.isascii()
        and cfg.instagram_account.isdecimal()
        and cfg.instagram_graph_version
        and cfg.instagram_secret.get_secret_value()
        and cfg.verify_token.get_secret_value()
        and vault.get("instagram_client_secret")
    ):
        raise ValueError("Incomplete Instagram receive-only configuration")
    return ReceiveOnly()


provider = configured(settings)
