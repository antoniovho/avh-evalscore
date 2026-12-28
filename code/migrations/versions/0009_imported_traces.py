"""Immutable external trace batches.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None
_SCHEMA = "avh_evalscore_v1"


def upgrade() -> None:
    op.create_table(
        "imported_traces",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("trace_id", sa.String(255), nullable=False),
        sa.Column("session_id", sa.String(255)),
        sa.Column("output", sa.Text(), nullable=False),
        sa.Column("trace", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema=_SCHEMA,
    )
    for column in ("trace_id", "session_id"):
        op.create_index(f"ix_imported_traces_{column}", "imported_traces", [column], schema=_SCHEMA)


def downgrade() -> None:
    op.drop_table("imported_traces", schema=_SCHEMA)
