"""Single synthetic request. No public endpoint. Mock transport required while deprecated."""

import httpx
from sqlalchemy.exc import IntegrityError

from . import ai, db


async def synthetic(transport, settings, diagnostics=None):
    if (
        not isinstance(transport, httpx.MockTransport)
        or settings.nvidia_model != ai.NANO
    ):
        raise ai.Unavailable
    day = db.today()

    async def reserve():
        try:
            async with db.engine.begin() as c:
                await c.execute(
                    db.connections.insert().values(
                        id="synthetic-test-05", rights={"reserved": day}
                    )
                )
        except IntegrityError:
            return False
        return await db.count(day, settings.nvidia_daily_request_limit)

    client = ai.Nim(settings, transport)
    result, tokens = await client.infer(
        {"message": "Could we discuss a Python developer vacancy?"},
        reserve,
        single=True,
    )
    await db.count(day, settings.nvidia_daily_request_limit, tokens)
    if diagnostics is not None:
        diagnostics.update(client.metrics)
    return result, tokens
