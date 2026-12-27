"""Comparison of a candidate run against a baseline run of the same evaluation."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from random import Random
from uuid import UUID

from evalscore.domain.model.analysis.run_statistics import CaseOutcome, RunStatistics
from evalscore.domain.model.analysis.statistics import (
    PairedComparison,
    compare_case_scores,
    relative_increase,
)
from evalscore.domain.model.comparisons.gate import GateVerdict
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.evaluations.metric_catalog import MetricKind

CASE_SCORE_CHANGE_THRESHOLD = 0.01
MAX_COMPARED_CASES = 10_000


class CaseChange(StrEnum):
    """How a case moved between the baseline and the candidate run."""

    REGRESSION = "REGRESSION"
    IMPROVEMENT = "IMPROVEMENT"
    UNCHANGED = "UNCHANGED"
    ADDED = "ADDED"
    REMOVED = "REMOVED"


_CHANGE_ORDER = {
    CaseChange.REGRESSION: 0,
    CaseChange.IMPROVEMENT: 1,
    CaseChange.REMOVED: 2,
    CaseChange.ADDED: 3,
    CaseChange.UNCHANGED: 4,
}


@dataclass(frozen=True)
class ComparedRun:
    """Aggregate statistics of one side of a comparison."""

    run_id: UUID
    statistics: RunStatistics


@dataclass(frozen=True)
class ComparisonSummary:
    """Statistics of both runs and the candidate minus baseline deltas."""

    baseline: ComparedRun
    candidate: ComparedRun
    pass_rate_delta: float | None
    score_delta: float | None
    cost_increase: float | None


@dataclass(frozen=True)
class MetricComparison:
    """Mean score and pass rate of one metric in both runs; ``None`` when not scored."""

    metric_id: str
    kind: MetricKind
    baseline_mean: float | None
    candidate_mean: float | None
    delta: float | None
    baseline_pass_rate: float | None
    candidate_pass_rate: float | None


@dataclass(frozen=True)
class CaseComparison:
    """Outcome of one case in both runs, matched by case id."""

    case_id: UUID
    baseline_score: float | None
    candidate_score: float | None
    delta: float | None
    baseline_pass_rate: float | None
    candidate_pass_rate: float | None
    change: CaseChange


@dataclass(frozen=True)
class RunComparison:
    """Candidate run measured against a baseline; ``gate`` is set when a policy exists."""

    run_id: UUID
    baseline_run_id: UUID
    summary: ComparisonSummary
    metrics: tuple[MetricComparison, ...]
    cases: tuple[CaseComparison, ...]
    regressions: int
    improvements: int
    significance: PairedComparison
    gate: GateVerdict | None = None


def compare_runs(
    run_id: UUID,
    results: Sequence[EvaluationResult],
    baseline_run_id: UUID,
    baseline_results: Sequence[EvaluationResult],
) -> RunComparison:
    """Compare a candidate run with a baseline run; deterministic for the same inputs."""
    candidate = RunStatistics.from_results(results)
    baseline = RunStatistics.from_results(baseline_results)
    cases = sorted(
        (
            _case(case_id, baseline.cases.get(case_id), candidate.cases.get(case_id))
            for case_id in candidate.cases.keys() | baseline.cases.keys()
        ),
        key=lambda case: (_CHANGE_ORDER[case.change], str(case.case_id)),
    )
    return RunComparison(
        run_id=run_id,
        baseline_run_id=baseline_run_id,
        summary=ComparisonSummary(
            baseline=ComparedRun(baseline_run_id, baseline),
            candidate=ComparedRun(run_id, candidate),
            pass_rate_delta=_delta(candidate.pass_rate, baseline.pass_rate),
            score_delta=_delta(candidate.mean_score, baseline.mean_score),
            cost_increase=relative_increase(candidate.total_cost_usd, baseline.total_cost_usd),
        ),
        metrics=_metrics(candidate, baseline),
        cases=tuple(cases[:MAX_COMPARED_CASES]),
        regressions=sum(1 for case in cases if case.change is CaseChange.REGRESSION),
        improvements=sum(1 for case in cases if case.change is CaseChange.IMPROVEMENT),
        significance=compare_case_scores(
            candidate.case_scores(),
            baseline.case_scores(),
            Random(f"{run_id}:{baseline_run_id}:comparison"),
        ),
    )


def _delta(candidate: float | None, baseline: float | None) -> float | None:
    return candidate - baseline if candidate is not None and baseline is not None else None


def _metrics(candidate: RunStatistics, baseline: RunStatistics) -> tuple[MetricComparison, ...]:
    metric_ids = list(candidate.metrics) + [
        metric_id for metric_id in baseline.metrics if metric_id not in candidate.metrics
    ]
    kinds = {metric_id: metric.kind for metric_id, metric in baseline.metrics.items()} | {
        metric_id: metric.kind for metric_id, metric in candidate.metrics.items()
    }
    comparisons = []
    for metric_id in metric_ids:
        current = candidate.metrics.get(metric_id)
        reference = baseline.metrics.get(metric_id)
        candidate_mean = current.mean if current is not None else None
        baseline_mean = reference.mean if reference is not None else None
        comparisons.append(
            MetricComparison(
                metric_id=metric_id,
                kind=kinds[metric_id],
                baseline_mean=baseline_mean,
                candidate_mean=candidate_mean,
                delta=_delta(candidate_mean, baseline_mean),
                baseline_pass_rate=reference.pass_rate if reference is not None else None,
                candidate_pass_rate=current.pass_rate if current is not None else None,
            )
        )
    return tuple(comparisons)


def _case(
    case_id: UUID, baseline: CaseOutcome | None, candidate: CaseOutcome | None
) -> CaseComparison:
    baseline_score = baseline.mean_score if baseline is not None else None
    candidate_score = candidate.mean_score if candidate is not None else None
    delta = _delta(candidate_score, baseline_score)
    return CaseComparison(
        case_id=case_id,
        baseline_score=baseline_score,
        candidate_score=candidate_score,
        delta=delta,
        baseline_pass_rate=baseline.pass_rate if baseline is not None else None,
        candidate_pass_rate=candidate.pass_rate if candidate is not None else None,
        change=_change(baseline, candidate, delta),
    )


def _change(
    baseline: CaseOutcome | None, candidate: CaseOutcome | None, delta: float | None
) -> CaseChange:
    if baseline is None:
        return CaseChange.ADDED
    if candidate is None:
        return CaseChange.REMOVED
    if not math.isclose(candidate.pass_rate, baseline.pass_rate):
        return (
            CaseChange.IMPROVEMENT
            if candidate.pass_rate > baseline.pass_rate
            else CaseChange.REGRESSION
        )
    if delta is not None and abs(delta) > CASE_SCORE_CHANGE_THRESHOLD:
        return CaseChange.IMPROVEMENT if delta > 0 else CaseChange.REGRESSION
    return CaseChange.UNCHANGED
