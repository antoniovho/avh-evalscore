"""Durable prompt optimization jobs.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None
_SCHEMA = "avh_evalscore_v1"


def upgrade() -> None:
    op.create_table(
        "prompt_optimizations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "evaluation_id",
            sa.Uuid(),
            sa.ForeignKey(f"{_SCHEMA}.evaluations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "source_run_id",
            sa.Uuid(),
            sa.ForeignKey(f"{_SCHEMA}.evaluation_runs.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("source", postgresql.JSONB(), nullable=False),
        sa.Column("configuration", postgresql.JSONB(), nullable=False),
        sa.Column("candidates", postgresql.JSONB(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING','RUNNING','COMPLETED','FAILED')",
            name="ck_prompt_optimizations_status",
        ),
        schema=_SCHEMA,
    )
    op.create_index(
        "ix_prompt_optimizations_evaluation_id",
        "prompt_optimizations",
        ["evaluation_id"],
        schema=_SCHEMA,
    )
    op.create_index(
        "idx_prompt_optimizations_status_created_at",
        "prompt_optimizations",
        ["status", "created_at"],
        schema=_SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("prompt_optimizations", schema=_SCHEMA)
