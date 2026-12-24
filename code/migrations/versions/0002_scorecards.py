"""Scorecards: replace the single evaluator with weighted metrics and per-metric results.

Revision ID: 0002
Revises: 0001
Create Date: 2027-01-18

Existing evaluations and run snapshots become a scorecard with their former judge
and one metric; existing results keep their verdict as that metric's score, with
the former judge trace attached to it. Downgrading is only possible while every
scorecard still has exactly the shape of a former evaluator.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA = "avh_evalscore_v1"
_LEGACY_METRICS = "('G_EVAL', 'ANSWER_RELEVANCY', 'TOXICITY')"


def _scorecard(evaluator: str) -> str:
    return f"""
        jsonb_build_object(
            'judge', jsonb_build_object(
                'profile', {evaluator} -> 'profile', 'model', {evaluator} -> 'model'
            ),
            'metrics', jsonb_build_array(jsonb_build_object(
                'id', lower(replace({evaluator} ->> 'metric', '_', '-')),
                'kind', {evaluator} -> 'metric',
                'threshold', {evaluator} -> 'threshold',
                'weight', 1,
                'params', CASE
                    WHEN {evaluator} ->> 'criteria' IS NOT NULL
                        THEN jsonb_build_object('criteria', {evaluator} -> 'criteria')
                    ELSE '{{}}'::jsonb
                END
            ))
        )
    """


def _evaluator(scorecard: str) -> str:
    metric = f"({scorecard} -> 'metrics' -> 0)"
    return f"""
        jsonb_build_object(
            'profile', {scorecard} -> 'judge' -> 'profile',
            'model', {scorecard} -> 'judge' -> 'model',
            'threshold', {metric} -> 'threshold',
            'criteria', {metric} -> 'params' -> 'criteria',
            'metric', {metric} -> 'kind'
        )
    """


_UPGRADE = (
    f"ALTER TABLE {_SCHEMA}.evaluations RENAME COLUMN evaluator TO scorecard",
    f"UPDATE {_SCHEMA}.evaluations SET scorecard = {_scorecard('scorecard')}",
    f"""
    UPDATE {_SCHEMA}.evaluation_runs
    SET snapshot = (snapshot - 'evaluator')
        || jsonb_build_object('scorecard', {_scorecard("snapshot -> 'evaluator'")})
    WHERE snapshot ? 'evaluator'
    """,
    f"""
    UPDATE {_SCHEMA}.evaluation_runs
    SET snapshot = jsonb_set(
        snapshot,
        '{{evaluation}}',
        ((snapshot -> 'evaluation') - 'evaluator') || jsonb_build_object(
            'scorecard', {_scorecard("snapshot -> 'evaluation' -> 'evaluator'")}
        )
    )
    WHERE snapshot -> 'evaluation' ? 'evaluator'
    """,
    f"""
    ALTER TABLE {_SCHEMA}.evaluation_results
        ADD COLUMN metric_scores jsonb NOT NULL DEFAULT '[]'::jsonb
    """,
    f"""
    UPDATE {_SCHEMA}.evaluation_results AS result
    SET metric_scores = jsonb_build_array(jsonb_build_object(
        'id', metric -> 'id',
        'kind', metric -> 'kind',
        'score', to_jsonb(result.score),
        'passed', to_jsonb(result.passed),
        'reasoning', to_jsonb(result.reasoning),
        'judge_trace', result.judge_trace,
        'error_code', to_jsonb(result.error_code),
        'error_message', to_jsonb(result.error_message)
    ))
    FROM {_SCHEMA}.evaluation_runs AS run,
        LATERAL (
            SELECT COALESCE(run.snapshot -> 'evaluation', run.snapshot)
                -> 'scorecard' -> 'metrics' -> 0 AS metric
        ) AS snapshot_metric
    WHERE run.id = result.run_id
    """,
    f"ALTER TABLE {_SCHEMA}.evaluation_results ALTER COLUMN metric_scores DROP DEFAULT",
    f"ALTER TABLE {_SCHEMA}.evaluation_results DROP COLUMN judge_trace",
)

_DOWNGRADE = (
    f"""
    DO $$
    BEGIN
        IF EXISTS (
            SELECT 1 FROM {_SCHEMA}.evaluations
            WHERE jsonb_typeof(scorecard -> 'judge') IS DISTINCT FROM 'object'
                OR jsonb_array_length(scorecard -> 'metrics') <> 1
                OR scorecard -> 'metrics' -> 0 ->> 'kind' NOT IN {_LEGACY_METRICS}
        ) OR EXISTS (
            SELECT 1 FROM {_SCHEMA}.evaluation_runs,
                LATERAL (
                    SELECT COALESCE(snapshot -> 'evaluation', snapshot) -> 'scorecard' AS card
                ) AS snapshot_scorecard
            WHERE jsonb_typeof(card -> 'judge') IS DISTINCT FROM 'object'
                OR jsonb_array_length(card -> 'metrics') <> 1
                OR card -> 'metrics' -> 0 ->> 'kind' NOT IN {_LEGACY_METRICS}
        ) THEN
            RAISE EXCEPTION 'scorecards without a judge or with other than one legacy metric '
                'cannot be downgraded';
        END IF;
    END
    $$
    """,
    f"ALTER TABLE {_SCHEMA}.evaluation_results ADD COLUMN judge_trace jsonb NULL",
    f"""
    UPDATE {_SCHEMA}.evaluation_results
    SET judge_trace = NULLIF(metric_scores -> 0 -> 'judge_trace', 'null'::jsonb)
    """,
    f"ALTER TABLE {_SCHEMA}.evaluation_results DROP COLUMN metric_scores",
    f"""
    UPDATE {_SCHEMA}.evaluation_runs
    SET snapshot = jsonb_set(
        snapshot,
        '{{evaluation}}',
        ((snapshot -> 'evaluation') - 'scorecard') || jsonb_build_object(
            'evaluator', {_evaluator("snapshot -> 'evaluation' -> 'scorecard'")}
        )
    )
    WHERE snapshot -> 'evaluation' ? 'scorecard'
    """,
    f"""
    UPDATE {_SCHEMA}.evaluation_runs
    SET snapshot = (snapshot - 'scorecard')
        || jsonb_build_object('evaluator', {_evaluator("snapshot -> 'scorecard'")})
    WHERE snapshot ? 'scorecard'
    """,
    f"UPDATE {_SCHEMA}.evaluations SET scorecard = {_evaluator('scorecard')}",
    f"ALTER TABLE {_SCHEMA}.evaluations RENAME COLUMN scorecard TO evaluator",
)


def upgrade() -> None:
    for statement in _UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in _DOWNGRADE:
        op.execute(statement)
