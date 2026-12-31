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
