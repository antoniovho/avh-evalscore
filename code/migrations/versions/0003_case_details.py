"""Case details: variables, context passages, expected tools, and tags.

Revision ID: 0003
Revises: 0002
Create Date: 2027-01-25

Every new column is a JSONB value with an empty default, so existing cases keep
their behaviour and need no backfill.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA = "avh_evalscore_v1"
_TABLE = "evaluation_cases"
_COLUMNS = {
    "variables": "'{}'::jsonb",
    "context": "'[]'::jsonb",
    "retrieval_context": "'[]'::jsonb",
    "expected_tools": "'[]'::jsonb",
    "tags": "'[]'::jsonb",
}


def upgrade() -> None:
    for name, default in _COLUMNS.items():
        op.add_column(
            _TABLE,
            sa.Column(name, JSONB, nullable=False, server_default=sa.text(default)),
            schema=_SCHEMA,
        )


def downgrade() -> None:
    for name in reversed(_COLUMNS):
        op.drop_column(_TABLE, name, schema=_SCHEMA)
