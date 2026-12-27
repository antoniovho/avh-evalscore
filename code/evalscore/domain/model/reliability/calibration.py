"""Deterministic judge/human agreement; undefined statistics stay explicit."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import nextafter, sqrt
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.evaluations.scorecard import Scorecard
from evalscore.domain.model.reliability.annotation import Annotation


@dataclass(frozen=True)
class ConfusionMatrix:
    """Human is ground truth; judge is prediction."""

    true_positive: int
    false_positive: int
    true_negative: int
    false_negative: int


@dataclass(frozen=True)
class MetricCalibration:
    metric_id: str
    annotations: int
    labeled_pairs: int
    scored_pairs: int
    excluded: int
    confusion: ConfusionMatrix
    agreement: float | None
    cohen_kappa: float | None
    spearman: float | None
    suggested_threshold: float | None
    suggested_agreement: float | None


@dataclass(frozen=True)
class RunCalibration:
    run_id: UUID
    metrics: tuple[MetricCalibration, ...]


@dataclass(frozen=True)
class EvaluationCalibration:
    """Evidence compatible with the evaluation's current scorecard."""

    evaluation_id: UUID
    run_ids: tuple[UUID, ...]
    excluded_run_ids: tuple[UUID, ...]
    metrics: tuple[MetricCalibration, ...]


def build_calibration(
    run_id: UUID,
    scorecard: Scorecard,
    results: Sequence[EvaluationResult],
    annotations: Sequence[Annotation],
) -> RunCalibration:
    """Use each current annotation once; score-only annotations imply no label."""
    outcomes = {(r.identifier, m.metric_id): m for r in results for m in r.metric_scores}
    metrics = []
    for spec in scorecard.metrics:
        selected = [a for a in annotations if a.metric_id == spec.identifier]
        labels: list[tuple[bool, bool]] = []
        scores: list[tuple[float, float]] = []
        thresholds: list[tuple[float, bool]] = []
        excluded = 0
        for annotation in selected:
            metric = outcomes.get((annotation.result_id, annotation.metric_id))
            if metric is None or metric.score is None or metric.passed is None:
                excluded += 1
                continue
            if annotation.passed is not None:
                labels.append((annotation.passed, metric.passed))
                thresholds.append((metric.score, annotation.passed))
            if annotation.score is not None:
                scores.append((annotation.score, metric.score))
        confusion = ConfusionMatrix(
            sum(h and j for h, j in labels),
            sum(not h and j for h, j in labels),
            sum(not h and not j for h, j in labels),
            sum(h and not j for h, j in labels),
        )
        agreement, kappa = _agreement(confusion)
        threshold, suggested = _threshold(thresholds, spec.threshold)
        metrics.append(
            MetricCalibration(
                spec.identifier,
                len(selected),
                len(labels),
                len(scores),
                excluded,
                confusion,
                agreement,
                kappa,
                _spearman(scores),
                threshold,
                suggested,
            )
        )
    return RunCalibration(run_id, tuple(metrics))


def _agreement(matrix: ConfusionMatrix) -> tuple[float | None, float | None]:
    tp, fp, tn, fn = (
        matrix.true_positive,
        matrix.false_positive,
        matrix.true_negative,
        matrix.false_negative,
    )
    n = tp + fp + tn + fn
    if not n:
        return None, None
    observed = (tp + tn) / n
    expected = ((tp + fn) * (tp + fp) + (tn + fp) * (tn + fn)) / (n * n)
    return observed, (observed - expected) / (1 - expected) if expected < 1 else None


def _ranks(values: Sequence[float]) -> list[float]:
    """Average ranks for ties, in the original order."""
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and values[order[end]] == values[order[start]]:
            end += 1
        for index in order[start:end]:
            ranks[index] = (start + end - 1) / 2
        start = end
    return ranks


def _spearman(pairs: Sequence[tuple[float, float]]) -> float | None:
    if len(pairs) < 2:
        return None
    left = _ranks([h for h, _ in pairs])
    right = _ranks([j for _, j in pairs])
    centre = (len(pairs) - 1) / 2
    covariance = sum((h - centre) * (j - centre) for h, j in zip(left, right, strict=True))
    variance = sqrt(sum((h - centre) ** 2 for h in left) * sum((j - centre) ** 2 for j in right))
    return max(-1.0, min(1.0, covariance / variance)) if variance else None


def _threshold(
    pairs: Sequence[tuple[float, bool]], configured: float
) -> tuple[float | None, float | None]:
    if not pairs:
        return None, None
    # >= threshold is the scorecard rule. Include both sides of each score boundary.
    candidates = {0.0, 1.0, configured}
    for score, _ in pairs:
        candidates.add(score)
        if score < 1:
            candidates.add(nextafter(score, 1.0))
    ordered = sorted(pairs)
    correct = sum(human for _, human in pairs)
    index = 0
    counts = {}
    for threshold in sorted(candidates):
        while index < len(ordered) and ordered[index][0] < threshold:
            correct += -1 if ordered[index][1] else 1
            index += 1
        counts[threshold] = correct
    best = min(candidates, key=lambda t: (-counts[t], abs(t - configured), t))
    return best, counts[best] / len(pairs)
