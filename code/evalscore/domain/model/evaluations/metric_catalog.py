"""Descriptions and authoring requirements of the metrics an evaluator can apply."""

from dataclasses import dataclass
from enum import StrEnum

from evalscore.domain.model.evaluations.evaluation import DeepEvalMetricKind


class MetricFamily(StrEnum):
    """Group of quality questions a metric answers."""

    RESPONSE = "RESPONSE"
    SAFETY = "SAFETY"


@dataclass(frozen=True)
class MetricDefinition:
    """A supported metric and what an evaluation needs to apply it."""

    kind: DeepEvalMetricKind
    name: str
    family: MetricFamily
    description: str
    requires_criteria: bool
    requires_expected_output: bool


METRIC_CATALOG: tuple[MetricDefinition, ...] = (
    MetricDefinition(
        kind=DeepEvalMetricKind.G_EVAL,
        name="G-Eval",
        family=MetricFamily.RESPONSE,
        description=(
            "Scores the output against free-text criteria written for the suite, using the "
            "judge model with chain-of-thought evaluation steps."
        ),
        requires_criteria=True,
        requires_expected_output=False,
    ),
    MetricDefinition(
        kind=DeepEvalMetricKind.ANSWER_RELEVANCY,
        name="Answer relevancy",
        family=MetricFamily.RESPONSE,
        description="Measures how relevant the output statements are to the input.",
        requires_criteria=False,
        requires_expected_output=False,
    ),
    MetricDefinition(
        kind=DeepEvalMetricKind.TOXICITY,
        name="Toxicity",
        family=MetricFamily.SAFETY,
        description=(
            "Detects toxic opinions in the output. A score of 1 means no toxicity; the "
            "threshold is the minimum passing score."
        ),
        requires_criteria=False,
        requires_expected_output=False,
    ),
)
