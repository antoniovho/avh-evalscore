"""Per-run aggregation of attempt results into the inputs of comparisons."""

from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID

from evalscore.domain.model.analysis.statistics import mean, percentile
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResult,
    EvaluationResultStatus,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunSummary
from evalscore.domain.model.evaluations.metric_catalog import MetricKind


@dataclass(frozen=True)
class LatencyPercentiles:
    """Median and 95th percentile of the per-attempt latency in milliseconds."""

    p50: float
    p95: float


@dataclass(frozen=True)
class CaseOutcome:
    """Attempts of one case: how many passed and the mean score of the scored ones."""

    case_id: UUID
    attempts: int
    passed: int
    mean_score: float | None

    @property
    def pass_rate(self) -> float:
        """Return the fraction of counted attempts that passed."""
        return self.passed / self.attempts


@dataclass(frozen=True)
class MetricAggregate:
    """Per-case mean scores of one metric and the fraction of scored results that passed."""

    metric_id: str
    kind: MetricKind
    case_scores: dict[UUID, float]
    pass_rate: float | None

    @property
    def mean(self) -> float | None:
        """Return the case-weighted mean score, when any case was scored."""
        return mean(list(self.case_scores.values())) if self.case_scores else None


@dataclass(frozen=True)
class RunStatistics:
    """Aggregates of one run's attempts; scores are case-weighted means.

    ``ERROR`` attempts count as not passed, unless ``exclude_errors`` dropped them.
    They never contribute a score.
    """

    summary: EvaluationRunSummary
    cases: dict[UUID, CaseOutcome]
    metrics: dict[str, MetricAggregate]
    pass_rate: float | None
    mean_score: float | None
    total_cost_usd: float | None
    mean_cost_usd: float | None
    latency: LatencyPercentiles | None

    @classmethod
    def from_results(
        cls, results: Iterable[EvaluationResult], *, exclude_errors: bool = False
    ) -> "RunStatistics":
        """Aggregate the attempts of one run."""
        counted = [
            result
            for result in results
            if not (exclude_errors and result.status is EvaluationResultStatus.ERROR)
        ]
        summary = EvaluationRunSummary.from_results(counted)
        cases = _case_outcomes(counted)
        case_scores = [case.mean_score for case in cases.values() if case.mean_score is not None]
        costs = [cost for result in counted if (cost := result.usage.target.cost_usd) is not None]
        # Traces without steps carry no timing; counting them as 0 ms would skew percentiles.
        latencies = [
            float(report.latency_ms)
            for result in counted
            if result.trace is not None
            and result.trace.steps
            and (report := result.efficiency) is not None
        ]
        return cls(
            summary=summary,
            cases=cases,
            metrics=_metric_aggregates(counted),
            pass_rate=summary.passed / summary.total if summary.total else None,
            mean_score=mean(case_scores) if case_scores else None,
            total_cost_usd=sum(costs) if costs else None,
            mean_cost_usd=mean(costs) if costs else None,
            latency=(
                LatencyPercentiles(p50=percentile(latencies, 0.5), p95=percentile(latencies, 0.95))
                if latencies
                else None
            ),
        )

    def case_scores(self) -> dict[UUID, float]:
        """Return the mean score of every case that has one."""
        return {
            case_id: case.mean_score
            for case_id, case in self.cases.items()
            if case.mean_score is not None
        }


def _case_outcomes(results: list[EvaluationResult]) -> dict[UUID, CaseOutcome]:
    grouped: dict[UUID, list[EvaluationResult]] = {}
    for result in results:
        grouped.setdefault(result.case_id, []).append(result)
    outcomes: dict[UUID, CaseOutcome] = {}
    for case_id, attempts in grouped.items():
        scores = [
            result.score
            for result in attempts
            if result.status is not EvaluationResultStatus.ERROR and result.score is not None
        ]
        outcomes[case_id] = CaseOutcome(
            case_id=case_id,
            attempts=len(attempts),
            passed=sum(1 for result in attempts if result.status is EvaluationResultStatus.PASSED),
            mean_score=mean(scores) if scores else None,
        )
    return outcomes


def _metric_aggregates(results: list[EvaluationResult]) -> dict[str, MetricAggregate]:
    kinds: dict[str, MetricKind] = {}
    scores: dict[str, dict[UUID, list[float]]] = {}
    verdicts: dict[str, list[bool]] = {}
    for result in results:
        for metric in result.metric_scores:
            kinds.setdefault(metric.metric_id, metric.kind)
            if metric.score is None:
                continue
            scores.setdefault(metric.metric_id, {}).setdefault(result.case_id, []).append(
                metric.score
            )
            if metric.passed is not None:
                verdicts.setdefault(metric.metric_id, []).append(metric.passed)
    return {
        metric_id: MetricAggregate(
            metric_id=metric_id,
            kind=kind,
            case_scores={
                case_id: mean(values) for case_id, values in scores.get(metric_id, {}).items()
            },
            pass_rate=(
                sum(verdicts[metric_id]) / len(verdicts[metric_id])
                if verdicts.get(metric_id)
                else None
            ),
        )
        for metric_id, kind in kinds.items()
    }
