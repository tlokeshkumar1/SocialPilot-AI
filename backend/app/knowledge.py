"""Optional public portfolio retrieval for separately authorized Telegram and Instagram senders."""

import asyncio
import json
import os
import re
from pathlib import Path

import httpx


def topics(text, owner, history, catalog):
    words = set(re.findall(r"\w+", text.casefold()))
    matches = [
        name
        for name in catalog
        if re.search(
            r"(?<!\w)" + re.escape(name.casefold()) + r"(?!\w)", text.casefold()
        )
    ]
    if matches:
        return matches[:3]
    if not owner.strip():
        return []
    named = owner.casefold().split()[0] in words
    recent = history[-1][0].casefold() if history else ""
    related = (
        named
        or bool(words & {"his", "her", "their", "uske", "athani"})
        or (
            len(words) <= 5
            and any(
                x in recent
                for x in ("github", owner.casefold().split()[0], "portfolio")
            )
        )
    )
    fields = words & {
        "projects",
        "portfolio",
        "skills",
        "experience",
        "repositories",
        "education",
        "built",
        "work",
    }
    if related and fields:
        return sorted(fields | (words & {"ai", "ml", "python"}))
    if named and words & {"who", "about", "kaun", "evaru"}:
        return ["profile"]
    return []


def settings(*, instagram=False):
    host = os.getenv("PINECONE_HOST", "").removeprefix("https://").rstrip("/")
    key = os.getenv("PINECONE_API_KEY", "")
    sender = os.getenv(
        "INSTAGRAM_KB_SENDER" if instagram else "SOCIALPILOT_KB_SENDER", ""
    )
    if not (
        key
        and sender.isdecimal()
        and re.fullmatch(r"[a-z0-9.-]+\.svc\.[a-z0-9.-]+\.pinecone\.io", host)
    ):
        raise ValueError("Check Pinecone host, key and pinned sender")
    data = json.loads(
        Path(
            os.environ["INSTAGRAM_KB_FILE" if instagram else "SOCIALPILOT_KB_FILE"]
        ).read_text(encoding="utf-8-sig")
    )
    if (
        not isinstance(data, dict)
        or not 1 <= len(data) <= 50
        or not all(
            isinstance(v, str) and 2 <= len(k) <= 60 and 1 <= len(v) <= 240
            for k, v in data.items()
        )
    ):
        raise ValueError("Expected up to 50 topic and public fact pairs")
    return (
        f"https://{host}/namespaces/public-v1/documents/",
        {"Api-Key": key, "X-Pinecone-Api-Version": "2026-10"},
        data,
    )


async def lookup(sender, payload, *, instagram=False):
    if str(sender) != os.getenv(
        "INSTAGRAM_KB_SENDER" if instagram else "SOCIALPILOT_KB_SENDER"
    ):
        return ""
    try:
        url, headers, data = settings(instagram=instagram)
        query = topics(
            payload["message"],
            payload["profile"]["owner"],
            [[item, ""] for item in payload.get("unanswered", [])]
            if instagram
            else payload["history"],
            data,
        )
        if not query:
            return ""
        async with httpx.AsyncClient(timeout=4, trust_env=False) as client:
            response = await asyncio.wait_for(
                client.post(
                    url + "search",
                    headers=headers,
                    json={
                        "top_k": 2,
                        "score_by": [
                            {
                                "type": "embed",
                                "fields": ["chunk_text"],
                                "query": " ".join(query),
                            }
                        ],
                        "include_fields": ["chunk_text"],
                    },
                ),
                5,
            )
            result = response.raise_for_status().json()
        facts = []
        for hit in result.get("matches", [])[:2]:
            name = hit["_id"]
            if (
                name in data
                and (
                    name in query
                    or (
                        not any(t in data for t in query)
                        and float(hit["_score"]) >= 0.45
                    )
                )
                and hit.get("chunk_text") == name + " " + data[name]
            ):
                facts.append(data[name])
        return " ".join(facts)
    except (
        TimeoutError,
        httpx.HTTPError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
    ):
        return ""


if __name__ == "__main__":
    url, headers, data = settings()
    docs = [{"_id": k, "chunk_text": k + " " + v} for k, v in data.items()]
    with httpx.Client(timeout=15, trust_env=False) as client:
        client.post(
            url + "upsert", headers=headers, json={"documents": docs}
        ).raise_for_status()
    print("Submitted approved public facts", len(docs))
