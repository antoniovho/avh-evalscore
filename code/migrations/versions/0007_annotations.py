"""Human annotations of immutable result metrics.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None
_SCHEMA = "avh_evalscore_v1"


def upgrade() -> None:
    op.create_table(
        "result_annotations",
        sa.Column("result_id", sa.Uuid(), nullable=False),
        sa.Column("metric_id", sa.String(100), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("comment", sa.String(4000), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("result_id", "metric_id"),
        sa.ForeignKeyConstraint(
            ["result_id"], [f"{_SCHEMA}.evaluation_results.id"], ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "passed IS NOT NULL OR score IS NOT NULL", name="ck_result_annotations_judgment"
        ),
        sa.CheckConstraint(
            "score IS NULL OR score BETWEEN 0 AND 1", name="ck_result_annotations_score"
        ),
        schema=_SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("result_annotations", schema=_SCHEMA)
