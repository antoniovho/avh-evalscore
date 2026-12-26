import pytest

from evalscore.domain.model.comparisons.gate import (
    GateCheckStatus,
    GateVerdictValue,
    evaluate_gate,
)
from evalscore.domain.model.comparisons.gate_policy import GateErrorPolicy
from evalscore.domain.model.exceptions.validation_error import ValidationError
from tests.mothers.comparisons import a_gate_policy
from tests.mothers.experiments import RUN_IDS, a_failed_attempt, a_scored_result


class TestGatePolicy:
    @pytest.mark.parametrize(
        "changes",
        [
            {"min_pass_rate": None},
            {"min_pass_rate": -0.01},
            {"min_pass_rate": 1.01},
            {"min_pass_rate": float("nan")},
            {"max_score_drop": -0.01},
            {"max_score_drop": 1.01},
            {"max_cost_increase": -0.01},
            {"max_cost_increase": 100.01},
            {"max_cost_increase": float("inf")},
            {"required_metrics": ("accuracy", "accuracy")},
            {"required_metrics": tuple(f"metric-{i}" for i in range(51))},
        ],
    )
    def test_when_rules_are_invalid_expect_validation_error(self, changes) -> None:
        with pytest.raises(ValidationError):
            a_gate_policy(**changes)

    def test_when_threshold_is_zero_expect_valid_policy(self) -> None:
        assert a_gate_policy(min_pass_rate=0).min_pass_rate == 0


class TestEvaluateGate:
    @pytest.mark.parametrize(
        ("error_policy", "verdict", "actual"),
        [(GateErrorPolicy.FAIL, "FAIL", 0.5), (GateErrorPolicy.EXCLUDE, "PASS", 1.0)],
    )
    def test_when_attempt_errors_expect_policy_applied_to_pass_rate_and_metrics(
        self, error_policy, verdict, actual
    ) -> None:
        result = evaluate_gate(
            a_gate_policy(error_policy=error_policy, required_metrics=("accuracy",)),
            RUN_IDS["fast"],
            [a_scored_result(1), a_failed_attempt(attempt=2)],
        )

        assert result.verdict == verdict
        assert [check.actual for check in result.checks] == [actual, actual]

    def test_when_limits_are_exactly_met_expect_pass_including_float_rounding(self) -> None:
        verdict = evaluate_gate(
            a_gate_policy(min_pass_rate=1, max_score_drop=0.1, max_cost_increase=0.2),
            RUN_IDS["fast"],
            [a_scored_result(0.7, cost_usd=0.12)],
            RUN_IDS["base"],
            [a_scored_result(0.8, cost_usd=0.1)],
        )

        assert verdict.verdict is GateVerdictValue.PASS
        assert all(check.status is GateCheckStatus.PASSED for check in verdict.checks)
        assert [check.actual for check in verdict.checks] == pytest.approx([1, 0.1, 0.2])

    def test_when_score_and_cost_limits_are_exceeded_expect_fail(self) -> None:
        verdict = evaluate_gate(
            a_gate_policy(max_score_drop=0.1, max_cost_increase=0.2),
            RUN_IDS["fast"],
            [a_scored_result(0.6, cost_usd=0.2)],
            RUN_IDS["base"],
            [a_scored_result(0.9, cost_usd=0.1)],
        )

        assert verdict.verdict is GateVerdictValue.FAIL
        assert [check.status for check in verdict.checks] == ["PASSED", "FAILED", "FAILED"]

    @pytest.mark.parametrize("baseline_cost", [None, 0.0])
    def test_when_baseline_cost_is_unusable_expect_cost_rule_skipped(self, baseline_cost) -> None:
        verdict = evaluate_gate(
            a_gate_policy(min_pass_rate=None, max_cost_increase=0),
            RUN_IDS["fast"],
            [a_scored_result(1, cost_usd=1)],
            RUN_IDS["base"],
            [a_scored_result(1, cost_usd=baseline_cost)],
        )

        assert verdict.verdict is GateVerdictValue.PASS
        assert verdict.checks[0].status is GateCheckStatus.SKIPPED
        assert verdict.checks[0].actual is None

    def test_when_no_baseline_exists_expect_relative_rules_skipped(self) -> None:
        verdict = evaluate_gate(
            a_gate_policy(min_pass_rate=None, max_score_drop=0, max_cost_increase=0),
            RUN_IDS["fast"],
            [a_scored_result(1)],
        )

        assert verdict.baseline_run_id is None
        assert verdict.verdict is GateVerdictValue.PASS
        assert all(check.status is GateCheckStatus.SKIPPED for check in verdict.checks)

    def test_when_all_errors_are_excluded_expect_checks_skipped(self) -> None:
        verdict = evaluate_gate(
            a_gate_policy(error_policy=GateErrorPolicy.EXCLUDE, required_metrics=("accuracy",)),
            RUN_IDS["fast"],
            [a_failed_attempt()],
        )

        assert verdict.verdict is GateVerdictValue.PASS
        assert all(check.status is GateCheckStatus.SKIPPED for check in verdict.checks)

    def test_when_required_metric_is_missing_expect_failed_check(self) -> None:
        verdict = evaluate_gate(
            a_gate_policy(required_metrics=("missing",)), RUN_IDS["fast"], [a_scored_result(1)]
        )

        assert verdict.verdict is GateVerdictValue.FAIL
        assert verdict.checks[-1].metric_id == "missing"
        assert verdict.checks[-1].actual == 0
