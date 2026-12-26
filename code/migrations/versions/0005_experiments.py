"""Experiments: one evaluation run per target variant, ranked on a leaderboard.

Revision ID: 0005
Revises: 0004
Create Date: 2027-03-01

Variant run statuses are not copied: they are read from evaluation_runs.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA = "avh_evalscore_v1"
_UPGRADE = (
    f"""
    CREATE TABLE {_SCHEMA}.experiments (
        id               uuid            NOT NULL,
        evaluation_id    uuid            NOT NULL,
        name             varchar(255)    NOT NULL,
        description      text            NULL,
        baseline_variant varchar(100)    NOT NULL,
        repetitions      integer         NOT NULL,
        arena_criteria   text            NULL,
        arena_status     varchar(32)     NOT NULL,
        arena_error      text            NULL,
        arena_matches    jsonb           NOT NULL,
        created_at       timestamptz(6)  NOT NULL,
        updated_at       timestamptz(6)  NOT NULL,
        CONSTRAINT experiments_pkey PRIMARY KEY (id),
        CONSTRAINT experiments_evaluation_id_fkey
            FOREIGN KEY (evaluation_id)
            REFERENCES {_SCHEMA}.evaluations (id)
            ON DELETE RESTRICT,
        CONSTRAINT ck_experiments_repetitions CHECK (repetitions BETWEEN 1 AND 10),
        CONSTRAINT ck_experiments_arena_status
            CHECK (arena_status IN ('NOT_REQUESTED', 'PENDING', 'RUNNING', 'COMPLETED', 'FAILED'))
    )
    """,
    f"""
    CREATE INDEX ix_experiments_evaluation_id
        ON {_SCHEMA}.experiments (evaluation_id)
    """,
    f"""
    CREATE INDEX idx_experiments_arena_status_created_at
        ON {_SCHEMA}.experiments (arena_status, created_at)
    """,
    f"""
    CREATE TABLE {_SCHEMA}.experiment_variants (
        experiment_id  uuid            NOT NULL,
        position       integer         NOT NULL,
        name           varchar(100)    NOT NULL,
        target         jsonb           NOT NULL,
        run_id         uuid            NOT NULL,
        CONSTRAINT experiment_variants_pkey PRIMARY KEY (experiment_id, position),
        CONSTRAINT experiment_variants_experiment_id_fkey
            FOREIGN KEY (experiment_id)
            REFERENCES {_SCHEMA}.experiments (id)
            ON DELETE CASCADE,
        CONSTRAINT experiment_variants_run_id_fkey
            FOREIGN KEY (run_id)
            REFERENCES {_SCHEMA}.evaluation_runs (id)
            ON DELETE RESTRICT,
        CONSTRAINT uq_experiment_variants_name UNIQUE (experiment_id, name),
        CONSTRAINT uq_experiment_variants_run_id UNIQUE (run_id),
        CONSTRAINT ck_experiment_variants_position CHECK (position >= 0)
    )
    """,
)


def upgrade() -> None:
    for statement in _UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    op.drop_table("experiment_variants", schema=_SCHEMA)
    op.drop_table("experiments", schema=_SCHEMA)
