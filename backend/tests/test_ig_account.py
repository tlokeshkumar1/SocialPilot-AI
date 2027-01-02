import sys

import httpx
import pytest

import instagram_pilot as pilot


@pytest.mark.parametrize(
    "flag,host",
    [
        ([], "graph.facebook.com"),
        (["--facebook-graph"], "graph.facebook.com"),
        (["--instagram-graph"], "graph.instagram.com"),
    ],
)
def test_host(monkeypatch, flag, host, capsys):
    monkeypatch.setattr(sys, "argv", ["pilot", "--check-token", *flag])
    monkeypatch.setattr(pilot.getpass, "getpass", lambda _: "fake-private")

    def get(self, url, params, headers):
        assert url == f"https://{host}/v27.0/{pilot.ACCOUNT}"
        assert params == {"fields": "id"}
        assert headers == {"Authorization": "Bearer fake-private"}
        return httpx.Response(200, json={"id": pilot.ACCOUNT})

    monkeypatch.setattr(httpx.Client, "get", get)
    pilot.main()
    assert "fake-private" not in capsys.readouterr().out


@pytest.mark.parametrize(
    "status,data",
    [
        (
            401,
            {"error": {"code": 190, "error_subcode": 463, "message": "fake-private"}},
        ),
        (302, {}),
        (200, {"id": "other"}),
    ],
)
def test_denied(status, data, capsys):
    def request(r):
        assert r.method == "GET"
        return httpx.Response(status, json=data)

    with pytest.raises(SystemExit):
        pilot.check_account("fake-private", transport=httpx.MockTransport(request))
    out = capsys.readouterr().out
    assert "fake-private" not in out
    if status == 401:
        assert "190 subcode 463" in out
