import asyncio
import os

import dramatiq
from dramatiq.brokers.redis import RedisBroker

from .main import db, drain

dramatiq.set_broker(RedisBroker(url=os.getenv("REDIS_URL", "redis://localhost:6379/0")))


@dramatiq.actor(max_retries=2)
def reconcile():
    async def run():
        try:
            await drain()
        finally:
            await db.engine.dispose()

    asyncio.run(run())


if __name__ == "__main__":
    import time

    while True:
        reconcile.send()
        time.sleep(60)
