from datetime import datetime, timezone

from sqlalchemy import JSON, Column, ForeignKey, Integer, MetaData, String, Table
from sqlalchemy.ext.asyncio import create_async_engine

from .ai import cfg

engine = create_async_engine(cfg.database_url.get_secret_value(), hide_parameters=True)
meta = MetaData()


def table(name, *cols):
    return Table(name, meta, Column("id", String, primary_key=True), *cols)


def col(name, t=String):
    return Column(name, t, nullable=False)


users = table("owners", col("password"), col("settings", JSON))
sessions = table(
    "sessions", col("refresh"), col("expires", Integer), col("generation", Integer)
)
contacts = table("contacts", col("policy", JSON))
events = table(
    "events", col("contact"), col("created"), col("state"), col("body", JSON)
)
outbox = table(
    "outbox",
    Column("event", String, ForeignKey("events.id", ondelete="CASCADE"), unique=True),
    col("state"),
)
audit = table("audit", col("created"), col("action"))
usage = table("usage", col("attempts", Integer), col("tokens", Integer))


def now():
    return datetime.now(timezone.utc).isoformat()


def today():
    return now()[:10]


async def count(day, limit, tokens=None):
    from sqlalchemy.dialects.postgresql import insert as postgres
    from sqlalchemy.dialects.sqlite import insert as sqlite

    async with engine.begin() as c:
        ins = sqlite if c.dialect.name == "sqlite" else postgres
        await c.execute(
            ins(usage).values(id=day, attempts=0, tokens=0).on_conflict_do_nothing()
        )
        q = usage.update().where(usage.c.id == day)
        if tokens is None:
            q = q.where(usage.c.attempts < limit).values(attempts=usage.c.attempts + 1)
        else:
            q = q.values(tokens=usage.c.tokens + tokens)
        return (await c.execute(q)).rowcount == 1


connections = table("connections", col("rights", JSON))
