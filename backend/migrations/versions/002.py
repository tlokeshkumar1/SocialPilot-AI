import sqlalchemy as sa
from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.create_table(
        "connections",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("rights", sa.JSON, nullable=False),
    )


def downgrade():
    op.drop_table("connections")
