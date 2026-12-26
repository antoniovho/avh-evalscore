"""Statistical leaderboard of the variants of a finished experiment."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import combinations, zip_longest
from random import Random
from uuid import UUID

from evalscore.domain.model.analysis.run_statistics import LatencyPercentiles, RunStatistics
from evalscore.domain.model.analysis.statistics import (
    BOOTSTRAP_RESAMPLES,
    CONFIDENCE_LEVEL,
    Duel,
    Estimate,
    PairedComparison,
    ParetoPoint,
    bootstrap_estimate,
    bradley_terry_elo,
    compare_case_scores,
    mean,
    pareto_optimal,
    pass_at_k,
    pass_hat_k,
)
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRunStatus,
    EvaluationRunSummary,
)
from evalscore.domain.model.evaluations.metric_catalog import MetricKind
from evalscore.domain.model.experiments.experiment import (
    ArenaStatus,
    Experiment,
    ExperimentVariant,
)
from evalscore.domain.model.traces.trace_efficiency import tool_call_keys

MAX_TOOL_CONFUSION_ENTRIES = 1000
MAX_TOOL_CONFUSION_NAME_LENGTH = 100


class RatingSource(StrEnum):
    """Evidence behind the Elo ratings: judge preferences or per-case score duels."""

    SCORE = "SCORE"
    ARENA = "ARENA"


@dataclass(frozen=True)
class MetricEstimate:
    """Bootstrap estimate of one scorecard metric for one variant."""

    metric_id: str
    kind: MetricKind
    estimate: Estimate
    pass_rate: float


@dataclass(frozen=True)
class ToolConfusion:
    """How often an expected tool was answered by a chosen one, position by position."""

    expected: str | None
    chosen: str | None
    count: int


@dataclass(frozen=True)
class LeaderboardEntry:
    """Ranked statistics of one variant; statistics exist only for completed runs."""

    variant: str
    run_id: UUID
    run_status: EvaluationRunStatus
    rank: int
    attempts: EvaluationRunSummary
    pass_rate: float | None
    score: Estimate | None
    metrics: tuple[MetricEstimate, ...]
    pass_at_k: float | None
    pass_hat_k: float | None
    mean_cost_usd: float | None
    total_cost_usd: float | None
    latency: LatencyPercentiles | None
    elo: float | None
    wins: int
    losses: int
    ties: int
    pareto: bool
    comparison: PairedComparison | None
    tool_confusion: tuple[ToolConfusion, ...]


@dataclass(frozen=True)
class Leaderboard:
    """Variants of an experiment ranked by rating, then by mean score."""

    experiment_id: UUID
    evaluation_id: UUID
    baseline_variant: str
    k: int
    rating_source: RatingSource
    confidence_level: float
    bootstrap_resamples: int
    entries: tuple[LeaderboardEntry, ...]


def build_leaderboard(
    experiment: Experiment,
    results_by_variant: Mapping[str, Sequence[EvaluationResult]],
    expected_tools: Mapping[UUID, tuple[str, ...]],
) -> Leaderboard:
    """Rank the variants of a finished experiment.

    ``results_by_variant`` holds the attempts of completed runs only; variants without
    them get no statistics and rank last. ``expected_tools`` maps each case to the tool
    names it expects, in order.
    """
    statistics = {
        variant.name: RunStatistics.from_results(results_by_variant[variant.name])
        for variant in experiment.variants
        if variant.run_status is EvaluationRunStatus.COMPLETED
        and results_by_variant.get(variant.name)
    }
    source, duels = _duels(experiment, statistics)
    ratings = _ratings(list(statistics), duels)
    records = _records(duels)
    pareto = pareto_optimal(
        {
            name: ParetoPoint(
                score=stats.mean_score,
                cost=stats.mean_cost_usd,
                latency=stats.latency.p50 if stats.latency else None,
            )
            for name, stats in statistics.items()
        }
    )
    baseline = statistics.get(experiment.baseline_variant)
    unranked = [
        _entry(
            experiment,
            variant,
            statistics.get(variant.name),
            results_by_variant.get(variant.name, ()),
            expected_tools,
            rating=ratings.get(variant.name),
            record=records.get(variant.name, (0, 0, 0)),
            pareto=variant.name in pareto,
            baseline=baseline,
        )
        for variant in experiment.variants
    ]
    ordered = sorted(unranked, key=_rank_key)
    return Leaderboard(
        experiment_id=experiment.identifier,
        evaluation_id=experiment.evaluation_id,
        baseline_variant=experiment.baseline_variant,
        k=experiment.repetitions,
        rating_source=source,
        confidence_level=CONFIDENCE_LEVEL,
        bootstrap_resamples=BOOTSTRAP_RESAMPLES,
        entries=tuple(
            _with_rank(entry, position) for position, entry in enumerate(ordered, start=1)
        ),
    )


def _duels(
    experiment: Experiment, statistics: Mapping[str, RunStatistics]
) -> tuple[RatingSource, list[Duel]]:
    if experiment.arena_status is ArenaStatus.COMPLETED and experiment.arena_matches:
        duels = [
            Duel(match.winner, loser, match.winner)
            for match in experiment.arena_matches
            for loser in match.contestants
            if loser != match.winner and statistics.keys() >= {loser, match.winner}
        ]
        return RatingSource.ARENA, duels
    duels = []
    for first, second in combinations(statistics, 2):
        first_scores = statistics[first].case_scores()
        second_scores = statistics[second].case_scores()
        for case_id in first_scores.keys() & second_scores.keys():
            delta = first_scores[case_id] - second_scores[case_id]
            winner = None if delta == 0 else first if delta > 0 else second
            duels.append(Duel(first, second, winner))
    return RatingSource.SCORE, duels


def _ratings(players: list[str], duels: list[Duel]) -> dict[str, float]:
    if not duels:
        return {}
    fitted = bradley_terry_elo(players, duels)
    involved = {duel.first for duel in duels} | {duel.second for duel in duels}
    return {player: rating for player, rating in fitted.items() if player in involved}


def _records(duels: list[Duel]) -> dict[str, tuple[int, int, int]]:
    wins: Counter[str] = Counter()
    losses: Counter[str] = Counter()
    ties: Counter[str] = Counter()
    for duel in duels:
        if duel.winner is None:
            ties.update((duel.first, duel.second))
            continue
        wins[duel.winner] += 1
        losses[duel.second if duel.winner == duel.first else duel.first] += 1
    players = wins.keys() | losses.keys() | ties.keys()
    return {player: (wins[player], losses[player], ties[player]) for player in players}


def _entry(
    experiment: Experiment,
    variant: ExperimentVariant,
    stats: RunStatistics | None,
    results: Sequence[EvaluationResult],
    expected_tools: Mapping[UUID, tuple[str, ...]],
    *,
    rating: float | None,
    record: tuple[int, int, int],
    pareto: bool,
    baseline: RunStatistics | None,
) -> LeaderboardEntry:
    wins, losses, ties = record
    common = {
        "variant": variant.name,
        "run_id": variant.run_id,
        "run_status": variant.run_status,
        "rank": 0,
        "elo": rating,
        "wins": wins,
        "losses": losses,
        "ties": ties,
        "pareto": pareto,
    }
    if stats is None:
        return LeaderboardEntry(
            **common,
            attempts=EvaluationRunSummary(),
            pass_rate=None,
            score=None,
            metrics=(),
            pass_at_k=None,
            pass_hat_k=None,
            mean_cost_usd=None,
            total_cost_usd=None,
            latency=None,
            comparison=None,
            tool_confusion=(),
        )
    seed = f"{experiment.identifier}:{variant.name}"
    case_scores = list(stats.case_scores().values())
    k = experiment.repetitions
    cases = list(stats.cases.values())
    return LeaderboardEntry(
        **common,
        attempts=stats.summary,
        pass_rate=stats.pass_rate,
        score=bootstrap_estimate(case_scores, Random(f"{seed}:score")) if case_scores else None,
        metrics=tuple(
            MetricEstimate(
                metric_id=metric.metric_id,
                kind=metric.kind,
                estimate=bootstrap_estimate(
                    list(metric.case_scores.values()), Random(f"{seed}:metric:{metric.metric_id}")
                ),
                pass_rate=metric.pass_rate,
            )
            for metric in stats.metrics.values()
            if metric.case_scores and metric.pass_rate is not None
            if metric.case_scores
        ),
        pass_at_k=mean([pass_at_k(case.attempts, case.passed, k) for case in cases]),
        pass_hat_k=mean([pass_hat_k(case.attempts, case.passed, k) for case in cases]),
        mean_cost_usd=stats.mean_cost_usd,
        total_cost_usd=stats.total_cost_usd,
        latency=stats.latency,
        comparison=_comparison(experiment, variant.name, stats, baseline, seed),
        tool_confusion=_tool_confusion(results, expected_tools),
    )


def _comparison(
    experiment: Experiment,
    variant: str,
    stats: RunStatistics,
    baseline: RunStatistics | None,
    seed: str,
) -> PairedComparison | None:
    if variant == experiment.baseline_variant or baseline is None:
        return None
    return compare_case_scores(
        stats.case_scores(), baseline.case_scores(), Random(f"{seed}:comparison")
    )


def _tool_confusion(
    results: Sequence[EvaluationResult], expected_tools: Mapping[UUID, tuple[str, ...]]
) -> tuple[ToolConfusion, ...]:
    counts: Counter[tuple[str | None, str | None]] = Counter()
    for result in results:
        expected = expected_tools.get(result.case_id)
        if not expected or result.trace is None:
            continue
        chosen = [name for name, _ in tool_call_keys(result.trace)]
        for wanted, called in zip_longest(expected, chosen):
            counts[(_bounded_name(wanted), _bounded_name(called))] += 1
    ordered = sorted(
        counts.items(), key=lambda item: (-item[1], item[0][0] or "", item[0][1] or "")
    )
    return tuple(
        ToolConfusion(expected=expected, chosen=chosen, count=count)
        for (expected, chosen), count in ordered[:MAX_TOOL_CONFUSION_ENTRIES]
    )


def _bounded_name(name: str | None) -> str | None:
    return name[:MAX_TOOL_CONFUSION_NAME_LENGTH] if name is not None else None


def _rank_key(entry: LeaderboardEntry) -> tuple[bool, bool, float, bool, float, str]:
    score = entry.score.mean if entry.score is not None else None
    return (
        entry.attempts.total == 0,
        entry.elo is None,
        -(entry.elo or 0.0),
        score is None,
        -(score or 0.0),
        entry.variant,
    )


def _with_rank(entry: LeaderboardEntry, rank: int) -> LeaderboardEntry:
    return replace(entry, rank=rank)
