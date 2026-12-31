"""Read-only Meta app subscription check. No message data, redirects or credential logging."""

import http.client
import json
import re
from urllib.parse import urlencode


def request(method, path, headers, body=None):
    conn = http.client.HTTPSConnection("graph.facebook.com", timeout=7)
    try:
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        return response.status, json.loads(response.read(262144))
    finally:
        conn.close()


def failure(phase, status, result):
    error = result.get("error", {})
    code = error.get("code")
    message = str(error.get("message", "")).lower()
    reason = "unspecified"
    for phrase, label in [
        ("client secret", "client_secret"),
        ("client_secret", "client_secret"),
        ("app secret", "app_secret"),
        ("validating application", "application_validation"),
        ("client id", "client_id"),
        ("app id", "app_id"),
        ("unsupported", "unsupported"),
        ("temporarily", "temporary"),
        ("unknown error", "unknown_error"),
    ]:
        if phrase in message:
            reason = label
            break
    return f"{phase} http={status} graph_code={code if type(code) is int else 'unknown'} reason={reason} transient={error.get('is_transient') is True}"


def audit(app_id, secret, expected_url):
    if not re.fullmatch(r"[0-9]{5,24}", app_id):
        return "invalid_app_id_format"
    phase = "credentials"
    try:
        body = urlencode(
            dict(
                client_id=app_id, client_secret=secret, grant_type="client_credentials"
            )
        ).encode("ascii")
        status, result = request(
            "POST",
            "/v27.0/oauth/access_token",
            {"Content-Type": "application/x-www-form-urlencoded"},
            body,
        )
        if status != 200 or "error" in result:
            return failure(phase, status, result)
        token = result.get("access_token")
        if not isinstance(token, str) or not re.fullmatch(r"[!-~]+", token):
            return "credentials unexpected_response"
        phase = "subscriptions"
        status, result = request(
            "GET",
            f"/v27.0/{app_id}/subscriptions",
            {"Authorization": "Bearer " + token},
        )
        if status != 200 or "error" in result:
            return failure(phase, status, result)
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
        return phase + " unavailable"
