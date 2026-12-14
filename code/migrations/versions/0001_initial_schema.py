"""Initial schema: evaluations, cases, runs and results.

Revision ID: 0001
Revises:
Create Date: 2026-12-14

Frozen copy of the schema created by the former postgres/init scripts. Never
edit an applied revision; add a new one instead.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_UPGRADE = (
    """
    CREATE TABLE avh_evalscore_v1.evaluations (
        id          uuid            NOT NULL,
        name        varchar(255)    NOT NULL,
        description text            NULL,
        target      jsonb           NOT NULL,
        evaluator   jsonb           NOT NULL,
        repetitions integer         NOT NULL,
        concurrency integer         NOT NULL,
        created_at  timestamptz(6)  NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at  timestamptz(6)  NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT evaluations_pkey PRIMARY KEY (id),
        CONSTRAINT ck_evaluations_repetitions CHECK (repetitions BETWEEN 1 AND 100),
        CONSTRAINT ck_evaluations_concurrency CHECK (concurrency BETWEEN 1 AND 20)
    )
    """,
    """
    CREATE TABLE avh_evalscore_v1.evaluation_cases (
        id              uuid            NOT NULL,
        evaluation_id   uuid            NOT NULL,
        kind            varchar(32)     NOT NULL,
        input           text            NULL,
        messages        jsonb           NOT NULL DEFAULT '[]'::jsonb,
        expected_output text            NULL,
        trajectory      jsonb           NULL,
        created_at      timestamptz(6)  NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at      timestamptz(6)  NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT evaluation_cases_pkey PRIMARY KEY (id),
        CONSTRAINT fk_evaluation_cases_evaluation
            FOREIGN KEY (evaluation_id)
            REFERENCES avh_evalscore_v1.evaluations (id)
            ON DELETE CASCADE,
        CONSTRAINT ck_evaluation_cases_kind
            CHECK (kind IN ('SINGLE_TURN', 'MULTI_TURN', 'TRAJECTORY'))
    )
    """,
    """
    CREATE INDEX ix_evaluation_cases_evaluation_id
        ON avh_evalscore_v1.evaluation_cases (evaluation_id)
    """,
    """
    CREATE TABLE avh_evalscore_v1.evaluation_runs (
        id            uuid            NOT NULL,
        evaluation_id uuid            NOT NULL,
        snapshot      jsonb           NOT NULL,
        status        varchar(32)     NOT NULL,
        created_at    timestamptz(6)  NOT NULL DEFAULT CURRENT_TIMESTAMP,
        started_at    timestamptz(6)  NULL,
        finished_at   timestamptz(6)  NULL,
        error         text            NULL,
        updated_at    timestamptz(6)  NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT evaluation_runs_pkey PRIMARY KEY (id),
        CONSTRAINT fk_evaluation_runs_evaluation
            FOREIGN KEY (evaluation_id)
            REFERENCES avh_evalscore_v1.evaluations (id)
            ON DELETE RESTRICT,
        CONSTRAINT ck_evaluation_runs_status
            CHECK (status IN ('CREATED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED'))
    )
    """,
    """
    CREATE INDEX ix_evaluation_runs_evaluation_id
        ON avh_evalscore_v1.evaluation_runs (evaluation_id)
    """,
    """
    CREATE INDEX ix_evaluation_runs_status
        ON avh_evalscore_v1.evaluation_runs (status)
    """,
    """
    CREATE INDEX idx_evaluation_runs_status_created_at
        ON avh_evalscore_v1.evaluation_runs (status, created_at)
    """,
    """
    CREATE TABLE avh_evalscore_v1.evaluation_results (
        id               uuid            NOT NULL,
        run_id           uuid            NOT NULL,
        case_id          uuid            NOT NULL,
        attempt          integer         NOT NULL,
        output           text            NULL,
        output_truncated boolean         NOT NULL DEFAULT false,
        status           varchar(16)     NOT NULL,
        score            double precision NULL,
        passed           boolean         NULL,
        reasoning        text            NULL,
        error_code       varchar(100)    NULL,
        error_message    text            NULL,
        trace            jsonb           NULL,
        judge_trace      jsonb           NULL,
        trajectory_check jsonb           NULL,
        created_at       timestamptz(6)  NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at       timestamptz(6)  NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT evaluation_results_pkey PRIMARY KEY (id),
        CONSTRAINT fk_evaluation_results_run
            FOREIGN KEY (run_id)
            REFERENCES avh_evalscore_v1.evaluation_runs (id)
            ON DELETE CASCADE,
        CONSTRAINT fk_evaluation_results_case
            FOREIGN KEY (case_id)
            REFERENCES avh_evalscore_v1.evaluation_cases (id)
            ON DELETE RESTRICT,
        CONSTRAINT uq_evaluation_results_run_case_attempt UNIQUE (run_id, case_id, attempt),
        CONSTRAINT ck_evaluation_results_attempt CHECK (attempt >= 1),
        CONSTRAINT ck_evaluation_results_score CHECK (score BETWEEN 0 AND 1),
        CONSTRAINT ck_evaluation_results_status CHECK (status IN ('PASSED', 'FAILED', 'ERROR')),
        CONSTRAINT ck_evaluation_results_status_consistency CHECK (
            (status = 'ERROR' AND score IS NULL AND passed IS NULL AND reasoning IS NULL
                AND error_code IS NOT NULL AND error_message IS NOT NULL)
            OR (status IN ('PASSED', 'FAILED') AND score IS NOT NULL AND reasoning IS NOT NULL
                AND passed IS NOT NULL AND passed = (status = 'PASSED')
                AND error_code IS NULL AND error_message IS NULL)
        )
    )
    """,
    """
    CREATE INDEX ix_evaluation_results_run_id
        ON avh_evalscore_v1.evaluation_results (run_id)
    """,
    """
    CREATE INDEX ix_evaluation_results_case_id
        ON avh_evalscore_v1.evaluation_results (case_id)
    """,
)

_TABLES = ("evaluation_results", "evaluation_runs", "evaluation_cases", "evaluations")


def upgrade() -> None:
    for statement in _UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for table in _TABLES:
        op.drop_table(table, schema="avh_evalscore_v1")
