from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRun,
    EvaluationRunStatus,
    EvaluationRunSummary,
)
from evalscore.domain.model.evaluations.evaluation import (
    DeepEvalMetricKind,
    Evaluation,
    EvaluatorConfiguration,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.exceptions.invalid_run_transition_error import InvalidRunTransitionError
from tests.mothers.evaluations import a_result, an_errored_result

FIXED_TIME = datetime(2026, 10, 30, 12, 0, tzinfo=UTC)
EVALUATION_ID = UUID("00000000-0000-0000-0000-000000000001")
RUN_ID = UUID("00000000-0000-0000-0000-000000000002")


class TestEvaluationRun:
    def test_when_created_run_starts_and_completes_expect_terminal_status(self) -> None:
        evaluation_run = _a_created_evaluation_run()

        evaluation_run.start(FIXED_TIME)
        evaluation_run.complete(FIXED_TIME)

        assert evaluation_run.status is EvaluationRunStatus.COMPLETED
        assert evaluation_run.started_at == FIXED_TIME
        assert evaluation_run.finished_at == FIXED_TIME

    def test_when_completed_run_starts_expect_invalid_transition(self) -> None:
        evaluation_run = _a_created_evaluation_run()
        evaluation_run.start(FIXED_TIME)
        evaluation_run.complete(FIXED_TIME)

        with pytest.raises(InvalidRunTransitionError) as raised:
            evaluation_run.start(FIXED_TIME)

        assert str(raised.value) == "cannot transition from COMPLETED to RUNNING"
        assert evaluation_run.status is EvaluationRunStatus.COMPLETED

    def test_when_created_run_cancels_expect_cancelled_status(self) -> None:
        evaluation_run = _a_created_evaluation_run()

        evaluation_run.cancel(FIXED_TIME)

        assert evaluation_run.status is EvaluationRunStatus.CANCELLED
        assert evaluation_run.finished_at == FIXED_TIME

    @pytest.mark.parametrize(
        "status",
        [
            EvaluationRunStatus.COMPLETED,
            EvaluationRunStatus.FAILED,
            EvaluationRunStatus.CANCELLED,
        ],
        ids=["completed", "failed", "cancelled"],
    )
    def test_when_terminal_run_cancels_expect_contextual_error_without_state_change(
        self, status: EvaluationRunStatus
    ) -> None:
        evaluation_run = _a_created_evaluation_run()
        evaluation_run.status = status
        evaluation_run.finished_at = FIXED_TIME
        cancelled_at = FIXED_TIME + timedelta(seconds=1)

        with pytest.raises(InvalidRunTransitionError) as raised:
            evaluation_run.cancel(cancelled_at)

        assert str(raised.value) == f"cannot transition from {status} to CANCELLED"
        assert evaluation_run.status is status
        assert evaluation_run.finished_at == FIXED_TIME


class TestEvaluationRunSummary:
    def test_when_results_have_mixed_outcomes_expect_counts_per_status(self) -> None:
        results = [
            a_result(),
            replace(a_result(), passed=False),
            replace(a_result(), passed=False),
            an_errored_result(),
        ]

        summary = EvaluationRunSummary.from_results(results)

        assert summary == EvaluationRunSummary(passed=1, failed=2, errored=1)
        assert summary.total == 4

    def test_when_run_has_no_results_expect_empty_summary(self) -> None:
        summary = EvaluationRunSummary.from_results([])

        assert summary == EvaluationRunSummary()
        assert summary.total == 0


def _a_created_evaluation_run() -> EvaluationRun:
    evaluation = Evaluation(
        identifier=EVALUATION_ID,
        name="Customer support response quality",
        description=None,
        target=TargetConfiguration(
            kind=TargetKind.LITELLM,
            profile="openai",
            model="openai/gpt-4.1-mini",
        ),
        evaluator=EvaluatorConfiguration(
            profile="openai",
            model="openai/gpt-4.1-mini",
            criteria="The response must be accurate and helpful.",
            metric=DeepEvalMetricKind.G_EVAL,
            threshold=0.8,
        ),
        repetitions=1,
        concurrency=1,
        created_at=FIXED_TIME,
        updated_at=FIXED_TIME,
    )
    return EvaluationRun(
        identifier=RUN_ID,
        evaluation_id=EVALUATION_ID,
        snapshot=evaluation,
        status=EvaluationRunStatus.CREATED,
        created_at=FIXED_TIME,
    )
