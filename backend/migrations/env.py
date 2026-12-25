import asyncio

from alembic import context

from app.db import engine, meta


def migrate(c):
    context.configure(connection=c, target_metadata=meta)
    with context.begin_transaction():
        context.run_migrations()


async def run():
    async with engine.begin() as c:
        await c.run_sync(migrate)
    await engine.dispose()


asyncio.run(run())
