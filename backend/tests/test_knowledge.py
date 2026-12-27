import asyncio
import json

import httpx

from app import knowledge


def test_routing(monkeypatch):
    data = {"OpenPulse": "A watch project"}
    calls = []
    monkeypatch.setenv("SOCIALPILOT_KB_SENDER", "123")
    monkeypatch.setattr(knowledge, "settings", lambda: ("https://mock/", {}, data))

    async def post(self, url, **kwargs):
        calls.append(kwargs["json"]["score_by"][0]["query"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "matches": [
                    {
                        "_id": "OpenPulse",
                        "chunk_text": "OpenPulse A watch project",
                        "_score": 0.54,
                    },
                    {"_id": "OpenPulse", "chunk_text": "unapproved", "_score": 1},
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)

    def ask(message, sender="123"):
        return asyncio.run(
            knowledge.lookup(
                sender, dict(message=message, history=[], profile={"owner": "Sam"})
            )
        )

    for message in [
        "hello",
        "who are you",
        "What is Python?",
        "What is GitHub?",
        "suggest project ideas",
    ]:
        assert not ask(message)
    assert not ask("OpenPulse", "999")
    assert not calls
    assert ask("Tell me about OpenPulse please") == "A watch project"
    assert calls == ["OpenPulse"]
    data["OpenPulse"] = "new description"
    assert not ask("OpenPulse")

    async def offline(*args, **kwargs):
        raise httpx.ReadTimeout("offline")

    monkeypatch.setattr(httpx.AsyncClient, "post", offline)
    assert not ask("OpenPulse")


def test_profile_settings(monkeypatch, tmp_path):
    path = tmp_path / "approved.json"
    path.write_text(json.dumps({"Demo": "Public project"}))
    for key, value in dict(
        PINECONE_API_KEY="test",
        PINECONE_HOST="demo.svc.example.pinecone.io",
        SOCIALPILOT_KB_SENDER="123",
        SOCIALPILOT_KB_FILE=str(path),
    ).items():
        monkeypatch.setenv(key, value)
    assert knowledge.settings()[0].endswith("/namespaces/public-v1/documents/")
    assert knowledge.topics("his skills", "Sam", [], {}) == ["skills"]
    assert knowledge.topics("projects", "Sam", [["his github", "ok"]], {}) == [
        "projects"
    ]
