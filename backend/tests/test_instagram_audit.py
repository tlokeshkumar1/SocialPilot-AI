import json
from unittest.mock import patch
from urllib.parse import parse_qs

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
        from unittest.mock import PropertyMock

        type(response).status = PropertyMock(side_effect=[200, status])
        response.read.side_effect = [
            b'{"access_token":"temporary"}',
            json.dumps(data).encode(),
        ]
        secret = " private+%#&|=@✓ "
        result = audit("123456", secret, "https://example.org/cb")
        assert expected in result
        first, last = conn.request.call_args_list
        assert first.args == ("POST", "/v27.0/oauth/access_token")
        assert parse_qs(first.kwargs["body"].decode())["client_secret"] == [secret]
        assert last.kwargs["headers"]["Authorization"] == "Bearer temporary"
        assert "private" not in result + capsys.readouterr().out
        assert conn.close.call_count == 2


@pytest.mark.parametrize(
    "data",
    [
        {"error": {"message": "private", "code": 101}},
        {"access_token": "bad\r\nprivate"},
    ],
)
def test_fail_closed(data):
    with patch("instagram_audit.request", return_value=(200, data)) as send:
        result = audit("123456", "private", "https://example.org")
        assert result.startswith("credentials") and "private" not in result
        assert send.call_count == 1


def test_exact_key(monkeypatch):
    import instagram_render

    secret = " 'private&+|#' "
    monkeypatch.setenv("META_APP_SECRET", secret)
    monkeypatch.setenv("VERIFY_TOKEN", "x" * 30)
    monkeypatch.delenv("SOCIALPILOT_AUDIT_META_ID", raising=False)
    with patch("instagram_render.callback_app") as cb:
        instagram_render.create_app()
        assert cb.call_args.args[1] == secret


def test_error_category_only():
    from instagram_audit import failure

    assert (
        failure(
            "credentials",
            400,
            {
                "error": {
                    "code": 1,
                    "message": "Error validating client secret: private",
                }
            },
        )
        == "credentials http=400 graph_code=1 reason=client_secret transient=False"
    )
