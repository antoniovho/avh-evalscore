"""Deterministic verdict of an evaluation gate policy for one run."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.analysis.run_statistics import RunStatistics
from evalscore.domain.model.analysis.statistics import relative_increase
from evalscore.domain.model.comparisons.gate_policy import GateErrorPolicy, GatePolicy
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResult,
    EvaluationResultStatus,
)

# Absorbs floating point noise so a value equal to its limit is not reported as a breach.
_TOLERANCE = 1e-9


class GateRule(StrEnum):
    """Rule of a gate policy."""

    MIN_PASS_RATE = "MIN_PASS_RATE"
    MAX_SCORE_DROP = "MAX_SCORE_DROP"
    MAX_COST_INCREASE = "MAX_COST_INCREASE"
    REQUIRED_METRIC = "REQUIRED_METRIC"


class GateCheckStatus(StrEnum):
    """Outcome of one check; SKIPPED checks cannot be evaluated and never fail the gate."""

    PASSED = "PASSED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class GateVerdictValue(StrEnum):
    """PASS when no check FAILED."""

    PASS = "PASS"
    FAIL = "FAIL"


@dataclass(frozen=True)
class GateCheck:
    """One rule of the policy checked against a run."""

    rule: GateRule
    status: GateCheckStatus
    metric_id: str | None = None
    actual: float | None = None
    limit: float | None = None
    detail: str | None = None


@dataclass(frozen=True)
class GateVerdict:
    """Checks of every rule set in the policy and the resulting verdict."""

    run_id: UUID
    baseline_run_id: UUID | None
    verdict: GateVerdictValue
    checks: tuple[GateCheck, ...]


def evaluate_gate(
    policy: GatePolicy,
    run_id: UUID,
    results: Sequence[EvaluationResult],
    baseline_run_id: UUID | None = None,
    baseline_results: Sequence[EvaluationResult] = (),
) -> GateVerdict:
    """Check a run against a policy; relative rules are SKIPPED without a baseline."""
    exclude_errors = policy.error_policy is GateErrorPolicy.EXCLUDE
    counted = [
        result
        for result in results
        if not (exclude_errors and result.status is EvaluationResultStatus.ERROR)
    ]
    candidate = RunStatistics.from_results(counted)
    baseline = (
        RunStatistics.from_results(baseline_results, exclude_errors=exclude_errors)
        if baseline_run_id is not None
        else None
    )
    checks: list[GateCheck] = []
    if policy.min_pass_rate is not None:
        checks.append(_min_pass_rate(candidate, policy.min_pass_rate))
    if policy.max_score_drop is not None:
        checks.append(_max_score_drop(candidate, baseline, policy.max_score_drop))
    if policy.max_cost_increase is not None:
        checks.append(_max_cost_increase(candidate, baseline, policy.max_cost_increase))
    checks.extend(_required_metric(counted, metric_id) for metric_id in policy.required_metrics)
    failed = any(check.status is GateCheckStatus.FAILED for check in checks)
    return GateVerdict(
        run_id=run_id,
        baseline_run_id=baseline_run_id,
        verdict=GateVerdictValue.FAIL if failed else GateVerdictValue.PASS,
        checks=tuple(checks),
    )


def _min_pass_rate(candidate: RunStatistics, limit: float) -> GateCheck:
    actual = candidate.pass_rate
    if actual is None:
        return _skipped(GateRule.MIN_PASS_RATE, limit, "No attempt was counted.")
    return _bounded(
        GateRule.MIN_PASS_RATE,
        actual,
        limit,
        passed=actual >= limit - _TOLERANCE,
        describe=lambda ok: (
            f"Pass rate {actual:.2f} is {'at least' if ok else 'below'} {limit:.2f}."
        ),
    )


def _max_score_drop(
    candidate: RunStatistics, baseline: RunStatistics | None, limit: float
) -> GateCheck:
    if baseline is None:
        return _skipped(GateRule.MAX_SCORE_DROP, limit, "The evaluation has no baseline.")
    if candidate.mean_score is None or baseline.mean_score is None:
        return _skipped(
            GateRule.MAX_SCORE_DROP, limit, "The run or its baseline has no mean score."
        )
    actual = baseline.mean_score - candidate.mean_score
    return _bounded(
        GateRule.MAX_SCORE_DROP,
        actual,
        limit,
        passed=actual <= limit + _TOLERANCE,
        describe=lambda ok: (
            f"Mean score drop {actual:.2f} {'is within' if ok else 'exceeds'} {limit:.2f}."
        ),
    )


def _max_cost_increase(
    candidate: RunStatistics, baseline: RunStatistics | None, limit: float
) -> GateCheck:
    if baseline is None:
        return _skipped(GateRule.MAX_COST_INCREASE, limit, "The evaluation has no baseline.")
    actual = relative_increase(candidate.total_cost_usd, baseline.total_cost_usd)
    if actual is None:
        return _skipped(
            GateRule.MAX_COST_INCREASE,
            limit,
            "The target cost is unknown or the baseline cost is zero.",
        )
    return _bounded(
        GateRule.MAX_COST_INCREASE,
        actual,
        limit,
        passed=actual <= limit + _TOLERANCE,
        describe=lambda ok: (
            f"Cost increase {actual:.2%} {'is within' if ok else 'exceeds'} {limit:.2%}."
        ),
    )


def _required_metric(counted: Sequence[EvaluationResult], metric_id: str) -> GateCheck:
    if not counted:
        return _skipped(GateRule.REQUIRED_METRIC, 1.0, "No attempt was counted.", metric_id)
    passed = sum(1 for result in counted if _passed_metric(result, metric_id))
    return _bounded(
        GateRule.REQUIRED_METRIC,
        passed / len(counted),
        1.0,
        passed=passed == len(counted),
        describe=lambda _: f"Metric '{metric_id}' passed {passed} of {len(counted)} attempts.",
        metric_id=metric_id,
    )


def _passed_metric(result: EvaluationResult, metric_id: str) -> bool:
    if result.status is EvaluationResultStatus.ERROR:
        return False
    return any(
        metric.metric_id == metric_id and metric.passed is True for metric in result.metric_scores
    )


def _bounded(
    rule: GateRule,
    actual: float,
    limit: float,
    *,
    passed: bool,
    describe: Callable[[bool], str],
    metric_id: str | None = None,
) -> GateCheck:
    return GateCheck(
        rule=rule,
        status=GateCheckStatus.PASSED if passed else GateCheckStatus.FAILED,
        metric_id=metric_id,
        actual=actual,
        limit=limit,
        detail=describe(passed),
    )


def _skipped(rule: GateRule, limit: float, detail: str, metric_id: str | None = None) -> GateCheck:
    return GateCheck(
        rule=rule,
        status=GateCheckStatus.SKIPPED,
        metric_id=metric_id,
        limit=limit,
        detail=detail,
    )
