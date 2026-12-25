"""Single synthetic request. No public endpoint. Mock transport required while deprecated."""

import httpx

from . import ai, db


async def synthetic(transport, settings):
    if (
        not isinstance(transport, httpx.MockTransport)
        or settings.nvidia_model != "openai/gpt-oss-20b"
    ):
        raise ai.Unavailable
    day = db.today()

    async def reserve():
        if not await db.count("probe-" + day, 1):
            return False
        return await db.count(day, settings.nvidia_daily_request_limit)

    return await ai.Nim(settings, transport).infer(
        {"message": "Could we discuss a Python developer vacancy?"}, reserve
    )
