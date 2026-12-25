from alembic import op
from sqlalchemy import JSON, Column, ForeignKey, Integer, MetaData, String, Table

revision = "001"
down_revision = None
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


def upgrade():
    meta.create_all(op.get_bind())


def downgrade():
    meta.drop_all(op.get_bind())
