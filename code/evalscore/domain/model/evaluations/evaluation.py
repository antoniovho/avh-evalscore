"""Evaluation definitions and target/judge configuration."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.exceptions.validation_error import ValidationError


class TargetKind(StrEnum):
    """Supported ways to invoke the system under evaluation."""

    LITELLM = "LITELLM"
    HTTP = "HTTP"
    AILLM_RUNTIME = "AILLM_RUNTIME"


class DeepEvalMetricKind(StrEnum):
    """DeepEval metrics implemented by this version of Evalscore."""

    G_EVAL = "G_EVAL"
    ANSWER_RELEVANCY = "ANSWER_RELEVANCY"
    TOXICITY = "TOXICITY"


@dataclass(frozen=True)
class TargetConfiguration:
    """Stable reference to a configured target without embedding secrets."""

    kind: TargetKind
    profile: str
    model: str | None = None

    def __post_init__(self) -> None:
        if not self.profile.strip():
            raise ValidationError("target profile cannot be empty")
        if self.kind in {TargetKind.LITELLM, TargetKind.AILLM_RUNTIME} and not self.model:
            raise ValidationError(f"a {self.kind.value} target requires a model")
        if self.kind is TargetKind.HTTP and self.model is not None:
            raise ValidationError("an HTTP target cannot define a model")


@dataclass(frozen=True)
class EvaluatorConfiguration:
    """Configuration for the DeepEval metric and its LLM-as-a-judge model."""

    profile: str
    model: str
    threshold: float
    criteria: str | None
    metric: DeepEvalMetricKind

    def __post_init__(self) -> None:
        if not self.profile.strip() or not self.model.strip():
            raise ValidationError("evaluator profile and model cannot be empty")
        if not 0 <= self.threshold <= 1:
            raise ValidationError("evaluator threshold must be between zero and one")
        if self.metric is DeepEvalMetricKind.G_EVAL and not (
            self.criteria and self.criteria.strip()
        ):
            raise ValidationError("the DeepEval G_EVAL metric requires criteria")


@dataclass
class Evaluation:
    """Aggregate root that owns authoring configuration and evaluation cases."""

    identifier: UUID
    name: str
    description: str | None
    target: TargetConfiguration
    evaluator: EvaluatorConfiguration
    repetitions: int
    concurrency: int
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        self._validate_configuration()

    def update(
        self,
        name: str,
        description: str | None,
        target: TargetConfiguration,
        evaluator: EvaluatorConfiguration,
        repetitions: int,
        concurrency: int,
        updated_at: datetime,
    ) -> None:
        """Replace mutable authoring configuration while preserving aggregate identity."""
        self.name = name
        self.description = description
        self.target = target
        self.evaluator = evaluator
        self.repetitions = repetitions
        self.concurrency = concurrency
        self.updated_at = updated_at
        self._validate_configuration()

    def _validate_configuration(self) -> None:
        if not self.name.strip():
            raise ValidationError("evaluation name cannot be empty")
        if not 1 <= self.repetitions <= 100:
            raise ValidationError("evaluation repetitions must be between one and one hundred")
        if not 1 <= self.concurrency <= 20:
            raise ValidationError("evaluation concurrency must be between one and twenty")
