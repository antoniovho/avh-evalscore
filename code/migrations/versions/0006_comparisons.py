"""Comparisons: the baseline run and the quality gate policy of each evaluation.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-26
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA = "avh_evalscore_v1"
_UPGRADE = (
    f"""
    CREATE TABLE {_SCHEMA}.evaluation_baselines (
        evaluation_id  uuid            NOT NULL,
        run_id         uuid            NOT NULL,
        updated_at     timestamptz(6)  NOT NULL,
        CONSTRAINT evaluation_baselines_pkey PRIMARY KEY (evaluation_id),
        CONSTRAINT evaluation_baselines_evaluation_id_fkey
            FOREIGN KEY (evaluation_id)
            REFERENCES {_SCHEMA}.evaluations (id)
            ON DELETE CASCADE,
        CONSTRAINT evaluation_baselines_run_id_fkey
            FOREIGN KEY (run_id)
            REFERENCES {_SCHEMA}.evaluation_runs (id)
            ON DELETE RESTRICT
    )
    """,
    f"""
    CREATE INDEX ix_evaluation_baselines_run_id
        ON {_SCHEMA}.evaluation_baselines (run_id)
    """,
    f"""
    CREATE TABLE {_SCHEMA}.evaluation_gate_policies (
        evaluation_id      uuid              NOT NULL,
        min_pass_rate      double precision  NULL,
        max_score_drop     double precision  NULL,
        max_cost_increase  double precision  NULL,
        required_metrics   jsonb             NOT NULL,
        error_policy       varchar(16)       NOT NULL,
        updated_at         timestamptz(6)    NOT NULL,
        CONSTRAINT evaluation_gate_policies_pkey PRIMARY KEY (evaluation_id),
        CONSTRAINT evaluation_gate_policies_evaluation_id_fkey
            FOREIGN KEY (evaluation_id)
            REFERENCES {_SCHEMA}.evaluations (id)
            ON DELETE CASCADE,
        CONSTRAINT ck_evaluation_gate_policies_min_pass_rate
            CHECK (min_pass_rate IS NULL OR min_pass_rate BETWEEN 0 AND 1),
        CONSTRAINT ck_evaluation_gate_policies_max_score_drop
            CHECK (max_score_drop IS NULL OR max_score_drop BETWEEN 0 AND 1),
        CONSTRAINT ck_evaluation_gate_policies_max_cost_increase
            CHECK (max_cost_increase IS NULL OR max_cost_increase BETWEEN 0 AND 100),
        CONSTRAINT ck_evaluation_gate_policies_error_policy
            CHECK (error_policy IN ('FAIL', 'EXCLUDE'))
    )
    """,
)


def upgrade() -> None:
    for statement in _UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    op.drop_table("evaluation_gate_policies", schema=_SCHEMA)
    op.drop_table("evaluation_baselines", schema=_SCHEMA)
