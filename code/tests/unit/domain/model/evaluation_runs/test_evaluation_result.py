from dataclasses import replace

import pytest

from evalscore.domain.model.evaluation_runs.evaluation_result import (
    MAX_ERROR_MESSAGE_LENGTH,
    EvaluationResult,
    EvaluationResultErrorCode,
    EvaluationResultStatus,
    TrajectoryCheck,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError
from tests.mothers.evaluations import (
    CASE_ID,
    NOW,
    RESULT_ID,
    RUN_ID,
    a_result,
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

        with pytest.raises(ValidationError):
            replace(errored, **changes)

    @pytest.mark.parametrize(
        ("changes", "message"),
        [
            ({"score": None}, "an evaluated result requires a score, verdict and reasoning"),
            ({"passed": None}, "an evaluated result requires a score, verdict and reasoning"),
            ({"reasoning": None}, "an evaluated result requires a score, verdict and reasoning"),
            ({"score": 1.5}, "evaluation result score must be between zero and one"),
            ({"error_message": "boom"}, "an evaluated result cannot have an error message"),
        ],
        ids=["no-score", "no-verdict", "no-reasoning", "score-out-of-range", "error-message"],
    )
    def test_when_evaluated_result_is_inconsistent_expect_validation_error(
        self, changes: dict[str, object], message: str
    ) -> None:
        result = a_result()

        with pytest.raises(ValidationError) as raised:
            replace(result, **changes)

        assert str(raised.value) == message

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
        assert bounded.judge_trace is not None and bounded.judge_trace.steps[0].truncated is True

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


def _a_target_error(error: Exception) -> EvaluationResult:
    return EvaluationResult.errored(
        identifier=RESULT_ID,
        run_id=RUN_ID,
        case_id=CASE_ID,
        attempt=1,
        error_code=EvaluationResultErrorCode.TARGET_INVOCATION_ERROR,
        error=error,
        created_at=NOW,
    )
