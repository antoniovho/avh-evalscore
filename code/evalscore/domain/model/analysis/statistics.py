"""Pure statistics used to compare runs: bootstrap intervals, pass@k, ratings and Pareto."""

import math
from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass
from random import Random

CONFIDENCE_LEVEL = 0.95
BOOTSTRAP_RESAMPLES = 1000
ELO_CENTRE = 1000.0
_ELO_SCALE = 400.0
_RATING_ITERATIONS = 500
_RATING_TOLERANCE = 1e-10
# A virtual tie against a reference player keeps undefeated strengths finite.
_RATING_PRIOR_WINS = 0.5


@dataclass(frozen=True)
class Estimate:
    """A mean with the bounds of its bootstrap confidence interval."""

    mean: float
    lower: float
    upper: float


@dataclass(frozen=True)
class PairedComparison:
    """Paired bootstrap of the per-case score difference against a baseline."""

    score_delta: float | None
    lower: float | None
    upper: float | None
    p_value: float | None
    significant: bool
    shared_cases: int

    @classmethod
    def unavailable(cls, shared_cases: int = 0) -> "PairedComparison":
        """Return a comparison without statistics, when no paired scores exist."""
        return cls(None, None, None, None, significant=False, shared_cases=shared_cases)


@dataclass(frozen=True)
class Duel:
    """One head-to-head outcome; ``winner`` is ``None`` for a tie."""

    first: str
    second: str
    winner: str | None


@dataclass(frozen=True)
class ParetoPoint:
    """Dimensions compared for Pareto optimality; ``None`` means unknown."""

    score: float | None
    cost: float | None
    latency: float | None


def mean(values: Sequence[float]) -> float:
    """Return the arithmetic mean of a non-empty sequence."""
    return math.fsum(values) / len(values)


def percentile(values: Sequence[float], fraction: float) -> float:
    """Return a percentile of a non-empty sequence using linear interpolation."""
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    below = math.floor(position)
    above = math.ceil(position)
    return ordered[below] + (ordered[above] - ordered[below]) * (position - below)


def bootstrap_estimate(
    values: Sequence[float],
    rng: Random,
    resamples: int = BOOTSTRAP_RESAMPLES,
    confidence: float = CONFIDENCE_LEVEL,
) -> Estimate:
    """Estimate the mean and its percentile-bootstrap confidence interval."""
    means = _resampled_means(values, rng, resamples)
    tail = (1 - confidence) / 2
    return Estimate(mean(values), percentile(means, tail), percentile(means, 1 - tail))


def paired_comparison(
    deltas: Sequence[float],
    rng: Random,
    resamples: int = BOOTSTRAP_RESAMPLES,
    confidence: float = CONFIDENCE_LEVEL,
) -> PairedComparison:
    """Compare paired per-case differences; significant when the interval excludes zero."""
    if not deltas:
        return PairedComparison.unavailable()
    means = _resampled_means(deltas, rng, resamples)
    tail = (1 - confidence) / 2
    lower = percentile(means, tail)
    upper = percentile(means, 1 - tail)
    at_or_below = sum(1 for value in means if value <= 0) / resamples
    at_or_above = sum(1 for value in means if value >= 0) / resamples
    return PairedComparison(
        score_delta=mean(deltas),
        lower=lower,
        upper=upper,
        p_value=min(1.0, 2 * min(at_or_below, at_or_above)),
        significant=lower > 0 or upper < 0,
        shared_cases=len(deltas),
    )


def compare_case_scores[K: Hashable](
    candidate: Mapping[K, float], baseline: Mapping[K, float], rng: Random
) -> PairedComparison:
    """Paired bootstrap of candidate minus baseline over the cases both scored."""
    shared = sorted((key for key in candidate if key in baseline), key=str)
    return paired_comparison([candidate[key] - baseline[key] for key in shared], rng)


def relative_increase(candidate: float | None, baseline: float | None) -> float | None:
    """Return ``(candidate - baseline) / baseline``; unknown without a non-zero baseline."""
    if candidate is None or baseline is None or baseline == 0:
        return None
    return (candidate - baseline) / baseline


def pass_at_k(attempts: int, passes: int, k: int) -> float:
    """Return the probability that at least one of ``k`` sampled attempts passes."""
    k = min(k, attempts)
    if attempts - passes < k:
        return 1.0
    return 1 - math.comb(attempts - passes, k) / math.comb(attempts, k)


def pass_hat_k(attempts: int, passes: int, k: int) -> float:
    """Return the probability that all ``k`` sampled attempts pass."""
    k = min(k, attempts)
    return math.comb(passes, k) / math.comb(attempts, k)


def bradley_terry_elo(players: Sequence[str], duels: Sequence[Duel]) -> dict[str, float]:
    """Fit Bradley-Terry strengths with minorisation-maximisation, on an Elo scale.

    Ties count as half a win for each side. Ratings are centred so that their mean
    is ``ELO_CENTRE``.
    """
    wins = dict.fromkeys(players, _RATING_PRIOR_WINS)
    games: dict[tuple[str, str], int] = {}
    for duel in duels:
        pair = (duel.first, duel.second) if duel.first < duel.second else (duel.second, duel.first)
        games[pair] = games.get(pair, 0) + 1
        if duel.winner is None:
            wins[duel.first] += 0.5
            wins[duel.second] += 0.5
        else:
            wins[duel.winner] += 1
    strengths = dict.fromkeys(players, 1.0)
    for _ in range(_RATING_ITERATIONS):
        updated = {
            player: wins[player] / _rating_denominator(player, strengths, games)
            for player in players
        }
        converged = all(
            abs(updated[player] - strengths[player]) < _RATING_TOLERANCE for player in players
        )
        strengths = updated
        if converged:
            break
    logs = {player: math.log10(strength) for player, strength in strengths.items()}
    centre = mean(list(logs.values()))
    return {player: ELO_CENTRE + _ELO_SCALE * (log - centre) for player, log in logs.items()}


def pareto_optimal(points: Mapping[str, ParetoPoint]) -> set[str]:
    """Return the names that no other point dominates on the dimensions both know."""
    return {
        name
        for name, point in points.items()
        if not any(
            _dominates(other, point) for other_name, other in points.items() if other_name != name
        )
    }


def _resampled_means(values: Sequence[float], rng: Random, resamples: int) -> list[float]:
    size = len(values)
    return [math.fsum(rng.choices(values, k=size)) / size for _ in range(resamples)]


def _rating_denominator(
    player: str, strengths: Mapping[str, float], games: Mapping[tuple[str, str], int]
) -> float:
    strength = strengths[player]
    denominator = 1 / (strength + 1.0)
    for (first, second), count in games.items():
        if player == first:
            denominator += count / (strength + strengths[second])
        elif player == second:
            denominator += count / (strength + strengths[first])
    return denominator


def _dominates(candidate: ParetoPoint, other: ParetoPoint) -> bool:
    # Orient every dimension so that larger is better.
    pairs = [
        (candidate.score, other.score),
        (_negated(candidate.cost), _negated(other.cost)),
        (_negated(candidate.latency), _negated(other.latency)),
    ]
    known = [(mine, theirs) for mine, theirs in pairs if mine is not None and theirs is not None]
    return (
        bool(known)
        and all(mine >= theirs for mine, theirs in known)
        and any(mine > theirs for mine, theirs in known)
    )


def _negated(value: float | None) -> float | None:
    return -value if value is not None else None
