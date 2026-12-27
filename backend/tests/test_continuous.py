import asyncio
import time

import httpx
import pytest
from sqlalchemy.ext.asyncio import create_async_engine
from test_selective import Lab

from app import db
from app.polling import Halt
from app.selective import LABEL, Selective

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def continuous(tmp_path, monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///" + str(tmp_path / "usage"))
    monkeypatch.setattr(db, "engine", engine)
    f = Lab(tmp_path / "pilot", True)
    try:
        with pytest.raises(Halt):
            Selective(f.profile, live=True, continuous=True)
        f.profile.data["connection"] = "alpha"
        f.rx = Selective(
            f.profile,
            f.transport,
            httpx.MockTransport(f.nim),
            live=True,
            continuous=True,
        )
        assert f.rx.stopped
        f.set(memory=1, hourly=2, cooldown=10)
        f.rx.stopped = f.rx.s["stop"] = False
        f.rx.client = f.transport
        f.rx.started = int(time.time())
        f.rx.deadline = float("inf")
        yield f
    finally:
        f.rx.stop()
        f.profile.conn.close()
        await engine.dispose()


async def test_multiple_messages(continuous):
    f = continuous
    await f.batch(f.msg(text="job"))
    assert len(f.sent) == 1
    await f.batch(f.msg(2, mid=6, text="job"))
    assert f.rx.cards["22"]["state"] == "cooldown active"
    assert len(f.inputs) == 1
    f.rx.s["sent"]["22"][0] -= 11
    await f.batch(f.msg(3, mid=7, text="another job"))
    assert len(f.sent) == len(f.inputs) == 2
    assert f.inputs[1]["history"] == [["job", f.sent[0]["text"][:90]]]
    assert all(m["chat_id"] == 22 and m["text"].startswith(LABEL) for m in f.sent)
    await f.batch(f.msg(4, mid=8, text="job"))
    assert f.rx.cards["22"]["state"] == "hourly limit reached"
    await f.batch(f.msg(5, mid=9, sender=44, text="job"))
    assert len(f.inputs) == 2
    assert await f.rx.usage() == dict(attempts=2, tokens=30)


async def test_no_poll_cap_and_revocation(continuous):
    f = continuous
    f.updates = [[] for _ in range(42)] + [
        [dict(update_id=1, business_connection={**f.connection, "is_enabled": False})]
    ]
    await asyncio.wait_for(f.rx.run(), 5)
    assert f.rx.stopped and not f.updates and not f.sent and not f.inputs


async def test_timeout_locks_session(continuous):
    f = continuous
    f.error = "timeout"
    await f.batch(f.msg(text="job"))
    assert f.rx.stopped and "22" in f.rx.s["uncertain"]
    assert len(f.sent) == 1
