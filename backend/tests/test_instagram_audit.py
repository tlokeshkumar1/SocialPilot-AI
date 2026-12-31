import json
from unittest.mock import patch

import pytest

from instagram_audit import audit


@pytest.mark.parametrize(
    "status,data,expected",
    [
        (
            200,
            {
                "data": [
                    {
                        "object": "instagram",
                        "callback_url": "https://example.org/cb",
                        "active": True,
                        "fields": [{"name": "messages"}],
                    }
                ]
            },
            "callback_match=True active=True messages=True",
        ),
        (
            200,
            {
                "data": [
                    {
                        "object": "instagram",
                        "callback_url": "https://other",
                        "active": False,
                        "fields": ["comments"],
                    }
                ]
            },
            "callback_match=False active=False messages=False",
        ),
        (200, {"data": []}, "instagram_subscription_not_listed"),
        (401, {"error": {"message": "private", "code": 190}}, "graph_code=190"),
        (302, {}, "http=302"),
        (200, {}, "unavailable"),
    ],
)
def test_audit(status, data, expected, capsys):
    with patch("instagram_audit.http.client.HTTPSConnection") as factory:
        conn = factory.return_value
        response = conn.getresponse.return_value
        response.status = status
        response.read.return_value = json.dumps(data).encode()
        result = audit("123456", "private", "https://example.org/cb")
        assert expected in result
        factory.assert_called_once_with("graph.facebook.com", timeout=7)
        assert conn.request.call_count == 1
        assert conn.request.call_args.args == ("GET", "/v27.0/123456/subscriptions")
        assert "private" not in result + capsys.readouterr().out
        conn.close.assert_called_once()


@pytest.mark.parametrize(
    "value,kind",
    [
        ("••••••••", "masked"),
        ("a b", "embedded_whitespace"),
        ("key_name-test", "plain"),
        ("META_APP_SECRET='" + ("d" * 32) + "'", "wrapped"),
        ("abc|123", "unexpected_delimiter"),
        ("\u200b" + "e" * 32, "wrapped"),
        ("a\u200b", "non_ascii"),
        ("EAA" + "f" * 90, "possible_access_token"),
    ],
)
def test_key_classification(value, kind):
    from instagram_audit import prepare_key

    key, label = prepare_key(value)
    assert label == kind
    if kind == "wrapped":
        assert len(key) == 32
    else:
        assert key == value


@pytest.mark.parametrize(
    "response,normalized",
    [
        ("app_authenticated callback_match=True active=True messages=True", True),
        ("http=401", False),
        ("app_authenticated callback_match=False active=True messages=True", False),
    ],
)
def test_wrapper_needs_confirmation(response, normalized, monkeypatch):
    import instagram_render

    secret = "d" * 32
    monkeypatch.setenv("VERIFY_TOKEN", "t" * 32)
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://example.org")
    monkeypatch.setenv("SOCIALPILOT_AUDIT_META_ID", "123456")
    monkeypatch.setenv("META_APP_SECRET", repr(secret))
    with (
        patch.object(instagram_render, "audit", return_value=response),
        patch.object(instagram_render, "callback_app") as app,
    ):
        instagram_render.create_app()
        assert app.call_args.args[1] == (secret if normalized else repr(secret))
