"""Read-only Meta app subscription check. No message data, redirects or credential logging."""

import http.client
import json
import re


def prepare_key(raw):
    """Recognize only explicit copy/paste wrappers. Never log credential material."""
    if re.fullmatch(r"[•●*·]+", raw):
        return raw, "masked"
    if raw.lower().startswith(("eaa", "igq", "iga")) and len(raw) > 60:
        return raw, "possible_access_token"
    value = raw.removeprefix("META_APP_SECRET=").strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        value = value[1:-1].strip()
    value = value.strip("﻿​‎‏").strip()
    if value != raw and re.fullmatch("[a-fA-F0-9]{32}", value):
        return value, "wrapped"
    if not raw.isascii():
        return raw, "non_ascii"
    if any(c.isspace() for c in raw):
        return raw, "embedded_whitespace"
    if not re.fullmatch(r"[A-Za-z0-9._~-]+", raw):
        return raw, "unexpected_delimiter"
    return raw, "plain"


def audit(app_id, secret, expected_url):
    if not re.fullmatch(r"[0-9]{5,24}", app_id):
        return "invalid_app_id_format"
    if prepare_key(secret)[1] != "plain":
        return "invalid_key_format"
    conn = http.client.HTTPSConnection("graph.facebook.com", timeout=7)
    try:
        # App access token travels only over TLS to Meta, never in a URL.
        conn.request(
            "GET",
            f"/v27.0/{app_id}/subscriptions",
            headers={
                "Authorization": f"Bearer {app_id}|{secret}",
                "Accept": "application/json",
            },
        )
        response = conn.getresponse()
        if response.status != 200:
            status = response.status
            try:
                code = json.loads(response.read(65536))["error"]["code"]
            except (ValueError, KeyError, TypeError):
                code = None
            return (
                f"http={status} graph_code={code if type(code) is int else 'unknown'}"
            )
        result = json.loads(response.read(262144))
        rows = result["data"]
        if not isinstance(rows, list):
            return "unexpected_response"
        records = [r for r in rows if r.get("object") == "instagram"]
        if not records:
            return "app_authenticated instagram_subscription_not_listed"

        def matches(row):
            return row.get("callback_url") == expected_url

        row = next((r for r in records if matches(r)), records[0])
        fields = [
            f.get("name") if isinstance(f, dict) else f for f in row.get("fields", [])
        ]
        return (
            f"app_authenticated callback_match={matches(row)} active={row.get('active') is True}"
            f" messages={'messages' in fields}"
        )
    except (
        OSError,
        http.client.HTTPException,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        RecursionError,
    ):
        return "unavailable"
    finally:
        conn.close()
