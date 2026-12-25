from dataclasses import replace

import pytest

from evalscore.domain.model.evaluation_runs.decision_audit import (
    MAX_AUDIT_TEXT_LENGTH,
    MAX_DECISION_AUDIT_ENTRIES,
    DecisionAuditEntry,
    DecisionVerdict,
)
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    MAX_ERROR_MESSAGE_LENGTH,
    EvaluationMetricResult,
    EvaluationResult,
    EvaluationResultErrorCode,
    EvaluationResultStatus,
    MetricResultErrorCode,
    TrajectoryCheck,
)
from evalscore.domain.model.evaluations.evaluation_case import TrajectoryStepExpectation
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin
from evalscore.domain.model.exceptions.invalid_evaluation_result_error import (
    InvalidEvaluationResultError,
)
from evalscore.domain.model.traces.evaluation_trace import TraceStepKind
from tests.mothers.evaluations import (
    CASE_ID,
    NOW,
    RESULT_ID,
    RUN_ID,
    a_decision_audit_entry,
    a_deterministic_metric,
    a_judge_trace,
    a_judged_metric,
    a_metric_result,
    a_result,
    a_scorecard,
    a_trace,
    an_errored_result,
)


class TestEvaluationResult:
    @pytest.mark.parametrize(
        ("passed", "expected"),
        [(True, EvaluationResultStatus.PASSED), (False, EvaluationResultStatus.FAILED)],
        ids=["passed", "failed"],
    )
    def test_when_result_has_a_verdict_expect_status_derived_from_it(
        self, passed: bool, expected: EvaluationResultStatus
    ) -> None:
        result = replace(a_result(), passed=passed)

        status = result.status

        assert status is expected

    def test_when_attempt_errored_expect_error_status_without_verdict_and_evidence_kept(
        self,
    ) -> None:
        result = an_errored_result()

        status = result.status

        assert status is EvaluationResultStatus.ERROR
        assert (result.score, result.passed, result.reasoning) == (None, None, None)
        assert result.error_code is EvaluationResultErrorCode.EVALUATION_ENGINE_ERROR
        assert result.error_message == "TimeoutError: judge did not answer"
        assert result.output == "Order ORD-123 is dispatched."
        assert result.trace == a_trace()

    @pytest.mark.parametrize(
        ("error", "expected"),
        [
            (RuntimeError(""), "RuntimeError"),
            (RuntimeError("  "), "RuntimeError"),
            (RuntimeError("target returned 503"), "RuntimeError: target returned 503"),
            (RuntimeError("x" * 986), "RuntimeError: " + "x" * 986),
        ],
        ids=["empty-message", "blank-message", "with-message", "exactly-at-limit"],
    )
    def test_when_error_is_described_expect_type_and_message(
        self, error: Exception, expected: str
    ) -> None:
        result = _a_target_error(error)

        assert result.error_message == expected

    def test_when_error_message_is_too_long_expect_bounded_truncated_message(self) -> None:
        error = RuntimeError("x" * MAX_ERROR_MESSAGE_LENGTH)

        result = _a_target_error(error)

        assert result.error_message is not None
        assert len(result.error_message) == MAX_ERROR_MESSAGE_LENGTH
        assert result.error_message.startswith("RuntimeError: xxx")
        assert result.error_message.endswith("…[truncated]")

    @pytest.mark.parametrize(
        "changes",
        [
            {"score": 0.5},
            {"passed": False},
            {"reasoning": "A verdict"},
            {"error_message": None},
            {"error_message": " "},
            {"error_message": "x" * (MAX_ERROR_MESSAGE_LENGTH + 1)},
        ],
        ids=["score", "passed", "reasoning", "no-message", "blank-message", "long-message"],
    )
    def test_when_errored_result_is_inconsistent_expect_validation_error(
        self, changes: dict[str, object]
    ) -> None:
        errored = an_errored_result()

        with pytest.raises(InvalidEvaluationResultError):
            replace(errored, **changes)

    @pytest.mark.parametrize(
        ("changes", "message"),
        [
            ({"score": None}, "an evaluated outcome requires a score, verdict and reasoning"),
            ({"passed": None}, "an evaluated outcome requires a score, verdict and reasoning"),
            ({"reasoning": None}, "an evaluated outcome requires a score, verdict and reasoning"),
            ({"score": 1.5}, "evaluation score must be between zero and one"),
            ({"error_message": "boom"}, "an evaluated outcome cannot have an error message"),
        ],
        ids=["no-score", "no-verdict", "no-reasoning", "score-out-of-range", "error-message"],
    )
    def test_when_evaluated_result_is_inconsistent_expect_internal_result_error(
        self, changes: dict[str, object], message: str
    ) -> None:
        result = a_result()

        with pytest.raises(InvalidEvaluationResultError) as raised:
            replace(result, **changes)

        assert str(raised.value) == message
        assert raised.value.code == "INVALID_EVALUATION_RESULT"
        assert raised.value.origin is ErrorOrigin.INTERNAL

    def test_when_errored_result_gets_failed_trajectory_check_expect_evidence_without_verdict(
        self,
    ) -> None:
        errored = an_errored_result()
        trajectory_check = TrajectoryCheck(trace_available=False, passed=False)

        result = errored.with_trajectory_check(trajectory_check)

        assert result.trajectory_check == trajectory_check
        assert result.status is EvaluationResultStatus.ERROR
        assert result.reasoning is None

    def test_when_result_is_bounded_expect_output_and_both_traces_bounded(self) -> None:
        result = replace(a_result(), output="o" * 30)

        bounded = result.bounded(20)

        assert bounded.output == "o" * 8 + "…[truncated]"
        assert bounded.output_truncated is True
        assert bounded.trace is not None and bounded.trace.steps[0].truncated is True
        judge_trace = bounded.metric_scores[0].judge_trace
        assert judge_trace is not None and judge_trace.steps[0].truncated is True

    def test_when_stored_output_was_truncated_expect_flag_kept_after_bounding(self) -> None:
        result = replace(an_errored_result(), output="short", output_truncated=True, trace=None)

        bounded = result.bounded(20)

        assert (bounded.output, bounded.output_truncated) == ("short", True)

    def test_when_result_has_traces_expect_target_and_judge_usage_separately(self) -> None:
        result = a_result()

        usage = result.usage

        assert usage.target.model_calls == 0
        assert usage.judge.model_calls == 1
        assert usage.judge.cost_usd is None

    def test_when_result_has_no_traces_expect_empty_usage(self) -> None:
        result = replace(an_errored_result(), trace=None)

        usage = result.usage

        assert (usage.target.model_calls, usage.judge.model_calls) == (0, 0)

    def test_when_attempt_errored_expect_every_metric_errored_with_the_same_stage(self) -> None:
        scorecard = a_scorecard(a_judged_metric("accuracy"), a_deterministic_metric("exact"))

        result = EvaluationResult.errored(
            identifier=RESULT_ID,
            run_id=RUN_ID,
            case_id=CASE_ID,
            attempt=1,
            scorecard=scorecard,
            error_code=EvaluationResultErrorCode.TARGET_INVOCATION_ERROR,
            error=TimeoutError("target timed out"),
            created_at=NOW,
        )

        assert [(m.metric_id, m.error_code) for m in result.metric_scores] == [
            ("accuracy", MetricResultErrorCode.TARGET_INVOCATION_ERROR),
            ("exact", MetricResultErrorCode.TARGET_INVOCATION_ERROR),
        ]

    def test_when_evaluated_result_contains_errored_metric_expect_validation_error(
        self,
    ) -> None:
        errored_metric = EvaluationMetricResult.errored(
            a_judged_metric(), MetricResultErrorCode.METRIC_EVALUATION_ERROR, "boom"
        )

        with pytest.raises(InvalidEvaluationResultError, match="cannot contain errored metrics"):
            replace(a_result(), metric_scores=(errored_metric,))


class TestFromMetricScores:
    def test_when_all_metrics_pass_expect_weighted_score_and_passed(self) -> None:
        scorecard = a_scorecard(
            replace(a_judged_metric("accuracy"), weight=3.0),
            replace(a_deterministic_metric("exact"), threshold=0.0),
        )

        result = _aggregate(scorecard, (_score("accuracy", 1.0, True), _score("exact", 0.0, True)))

        assert result.score == pytest.approx(0.75)
        assert result.passed is True
        assert result.reasoning == "All configured metrics met their thresholds."

    def test_when_one_metric_fails_expect_failed_with_metric_below_threshold(self) -> None:
        scorecard = a_scorecard(a_judged_metric("accuracy"), a_deterministic_metric("exact"))

        result = _aggregate(scorecard, (_score("accuracy", 0.9, True), _score("exact", 0.0, False)))

        assert result.status is EvaluationResultStatus.FAILED
        assert result.score == pytest.approx(0.45)
        assert result.reasoning == "Metrics below their thresholds: exact (0.00 < 1.00)."

    def test_when_any_metric_errored_expect_error_without_aggregate_and_metrics_kept(
        self,
    ) -> None:
        scorecard = a_scorecard(a_judged_metric("accuracy"), a_deterministic_metric("exact"))
        errored = EvaluationMetricResult.errored(
            a_judged_metric("accuracy"),
            MetricResultErrorCode.CASE_REQUIREMENTS_NOT_MET,
            "missing expectedOutput",
            judge_trace=a_judge_trace(),
        )

        result = _aggregate(scorecard, (errored, _score("exact", 1.0, True)))

        assert result.status is EvaluationResultStatus.ERROR
        assert (result.score, result.passed, result.reasoning) == (None, None, None)
        assert result.error_code is EvaluationResultErrorCode.EVALUATION_ENGINE_ERROR
        assert result.error_message == (
            "Metrics could not be evaluated: accuracy (CASE_REQUIREMENTS_NOT_MET)"
        )
        assert result.metric_scores[1].status is EvaluationResultStatus.PASSED
        assert result.usage.judge.model_calls == 1


class TestTrajectoryCheck:
    def test_when_trajectory_fails_expect_failed_verdict_and_aggregate_score_kept(self) -> None:
        check = TrajectoryCheck(
            trace_available=True,
            passed=False,
            missing_expected_steps=(TrajectoryStepExpectation(TraceStepKind.TOOL, "get_order"),),
        )

        result = a_result().with_trajectory_check(check)

        assert (result.score, result.passed) == (1.0, False)
        assert result.reasoning == (
            "All configured metrics met their thresholds. Trajectory validation failed: "
            "missing expected steps: TOOL:get_order."
        )


def _score(metric_id: str, score: float, passed: bool) -> EvaluationMetricResult:
    kind = a_judged_metric().kind if metric_id == "accuracy" else a_deterministic_metric().kind
    return EvaluationMetricResult(
        metric_id=metric_id, kind=kind, score=score, passed=passed, reasoning="Scored."
    )


def _aggregate(scorecard, metric_scores) -> EvaluationResult:
    return EvaluationResult.from_metric_scores(
        identifier=RESULT_ID,
        run_id=RUN_ID,
        case_id=CASE_ID,
        attempt=1,
        output="Order ORD-123 is dispatched.",
        scorecard=scorecard,
        metric_scores=metric_scores,
        created_at=NOW,
    )


def _a_target_error(error: Exception) -> EvaluationResult:
    return EvaluationResult.errored(
        identifier=RESULT_ID,
        run_id=RUN_ID,
        case_id=CASE_ID,
        attempt=1,
        scorecard=a_scorecard(),
        error_code=EvaluationResultErrorCode.TARGET_INVOCATION_ERROR,
        error=error,
        created_at=NOW,
    )


class TestDecisionAudit:
    def test_when_judge_output_is_too_long_expect_bounded_entry(self) -> None:
        entry = DecisionAuditEntry.bounded(
            step_id="m" * 200,
            available_tools=[f"tool-{index}" for index in range(60)],
            chosen_action="a" * (MAX_AUDIT_TEXT_LENGTH + 1),
            verdict=DecisionVerdict.WRONG,
            reason="r" * (MAX_AUDIT_TEXT_LENGTH + 1),
        )

        assert len(entry.step_id) == 100
        assert len(entry.available_tools) == 50
        assert len(entry.chosen_action) == len(entry.reason) == MAX_AUDIT_TEXT_LENGTH
        assert entry.better_alternative is None

    def test_when_entry_has_empty_step_id_expect_internal_result_error(self) -> None:
        with pytest.raises(InvalidEvaluationResultError, match="step id"):
            replace(a_decision_audit_entry(), step_id="")

    def test_when_metric_result_exceeds_audit_limit_expect_internal_result_error(self) -> None:
        entries = (a_decision_audit_entry(),) * (MAX_DECISION_AUDIT_ENTRIES + 1)

        with pytest.raises(InvalidEvaluationResultError, match="decision audit entries"):
            replace(a_metric_result(), decision_audit=entries)
