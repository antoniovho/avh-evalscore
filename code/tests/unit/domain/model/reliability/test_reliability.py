from dataclasses import replace
from uuid import uuid4

import pytest

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.reliability.annotation import Annotation
from evalscore.domain.model.reliability.calibration import ConfusionMatrix, build_calibration
from evalscore.domain.model.reliability.reliability import build_reliability
from tests.mothers.evaluations import NOW, a_judged_metric, a_scorecard
from tests.mothers.experiments import CASE_A, CASE_B, a_failed_attempt, a_scored_result


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"score": -0.1},
        {"score": 1.1},
        {"score": float("nan")},
        {"score": float("inf")},
        {"passed": True, "comment": "x" * 4001},
    ],
)
def test_invalid_annotation_rejected(kwargs):
    with pytest.raises(ValidationError):
        Annotation(uuid4(), "accuracy", NOW, **kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"passed": False},
        {"score": 0.0},
        {"score": 1.0},
        {"passed": True, "score": 0.2, "comment": "x" * 4000},
    ],
)
def test_valid_annotation_preserves_independent_judgments(kwargs):
    annotation = Annotation(uuid4(), "accuracy", NOW, **kwargs)
    for key, value in kwargs.items():
        assert getattr(annotation, key) == value


def test_reliability_includes_errors_and_weights_cases_equally():
    results = [
        a_scored_result(1, case_id=CASE_A),
        a_failed_attempt(case_id=CASE_A, attempt=2),
        a_scored_result(1, case_id=CASE_B),
        a_scored_result(1, case_id=CASE_B, attempt=2),
    ]
    report = build_reliability(uuid4(), results, 2)
    assert (report.pass_at_k, report.pass_hat_k) == (1, 0.5)
    assert [(c.attempts, c.passed) for c in report.cases] == [(2, 1), (2, 2)]
    assert build_reliability(uuid4(), results, 1).pass_at_k == 0.75


@pytest.mark.parametrize("k", [0, -1, 2])
def test_reliability_rejects_invalid_sample_size(k):
    with pytest.raises(ValidationError):
        build_reliability(uuid4(), [a_scored_result(1)], k)


def test_empty_reliability_has_no_estimate():
    report = build_reliability(uuid4(), [], 1)
    assert report.cases == ()
    assert report.pass_at_k is None and report.pass_hat_k is None


def calibrate(judge, humans, labels=None, threshold=0.5):
    results = [
        a_scored_result(score, attempt=i + 1, threshold=threshold) for i, score in enumerate(judge)
    ]
    annotations = [
        Annotation(
            result.identifier,
            "accuracy",
            NOW,
            passed=labels[i] if labels is not None else None,
            score=humans[i],
        )
        for i, result in enumerate(results)
    ]
    return build_calibration(
        uuid4(), a_scorecard(replace(a_judged_metric(), threshold=threshold)), results, annotations
    ).metrics[0]


def test_calibration_agreement_and_confusion_use_explicit_labels():
    metric = calibrate([0.1, 0.3, 0.7, 0.9], [0.1, 0.3, 0.7, 0.9], [False, True, False, True])
    assert metric.confusion == ConfusionMatrix(1, 1, 1, 1)
    assert metric.agreement == 0.5
    assert metric.cohen_kappa == 0
    assert metric.spearman == 1
    assert metric.suggested_agreement == 0.75
    assert metric.suggested_threshold == pytest.approx(0.3)


@pytest.mark.parametrize(
    ("human", "expected"), [([0, 0.5, 1], 1), ([1, 0.5, 0], -1), ([1, 1, 1], None)]
)
def test_spearman_positive_negative_and_constant(human, expected):
    assert calibrate([0, 0.5, 1], human).spearman == expected


def test_spearman_ties_use_average_ranks():
    assert calibrate([0, 0, 1], [0, 0.5, 1]).spearman == pytest.approx(0.8660254037844387)


def test_score_only_and_one_pair_do_not_imply_human_labels():
    metric = calibrate([0.7], [0.8])
    assert metric.scored_pairs == 1 and metric.labeled_pairs == 0
    assert metric.spearman is None and metric.cohen_kappa is None
    assert metric.suggested_threshold is None and metric.agreement is None


def test_constant_labels_have_undefined_kappa_but_perfect_agreement():
    metric = calibrate([0.7, 0.9], [None, None], [True, True])
    assert metric.cohen_kappa is None
    assert metric.agreement == 1
    assert metric.suggested_threshold == 0.5


def test_no_annotations_and_errored_metrics_are_excluded():
    result = a_failed_attempt()
    annotations = [
        Annotation(result.identifier, "accuracy", NOW, passed=False),
        Annotation(uuid4(), "accuracy", NOW, passed=True),
    ]
    metric = build_calibration(uuid4(), a_scorecard(), [result], annotations).metrics[0]
    assert (metric.annotations, metric.excluded, metric.labeled_pairs, metric.scored_pairs) == (
        2,
        2,
        0,
        0,
    )
    assert metric.agreement is None and metric.spearman is None
    empty = build_calibration(uuid4(), a_scorecard(), [], []).metrics[0]
    assert empty.annotations == 0 and empty.excluded == 0


def test_threshold_one_cannot_reject_score_one_and_suggestion_is_advisory():
    metric = calibrate([1, 1], [None, None], [False, False])
    assert metric.suggested_agreement == 0
    assert metric.suggested_threshold == 0.5
