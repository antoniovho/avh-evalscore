from dataclasses import dataclass
from uuid import UUID

from evalscore.domain.model.evaluations.evaluation import TargetConfiguration
from evalscore.domain.model.evaluations.evaluation_case import (
    ConversationMessage,
    EvaluationCaseKind,
    TrajectoryStepExpectation,
)
from evalscore.domain.model.evaluations.scorecard import Scorecard


@dataclass(frozen=True)
class CreateEvaluationCommand:
    """Create an evaluation aggregate."""

    name: str
    description: str | None
    target: TargetConfiguration
    scorecard: Scorecard
    repetitions: int = 1
    concurrency: int = 1


@dataclass(frozen=True)
class CreateEvaluationCaseCommand:
    """Create a case owned by an evaluation aggregate."""

    evaluation_id: UUID
    kind: EvaluationCaseKind
    input: str | None
    messages: tuple[ConversationMessage, ...]
    expected_output: str | None
    expected_steps: tuple[TrajectoryStepExpectation, ...] = ()
    forbidden_steps: tuple[TrajectoryStepExpectation, ...] = ()
    strict_order: bool = True


@dataclass(frozen=True)
class UpdateEvaluationCommand:
    """Fully resolved mutable configuration for an existing evaluation."""

    name: str
    description: str | None
    target: TargetConfiguration
    scorecard: Scorecard
    repetitions: int
    concurrency: int


@dataclass(frozen=True)
class UpdateEvaluationCaseCommand:
    """Fully resolved mutable content for an existing evaluation case."""

    kind: EvaluationCaseKind
    input: str | None
    messages: tuple[ConversationMessage, ...]
    expected_output: str | None
    expected_steps: tuple[TrajectoryStepExpectation, ...] = ()
    forbidden_steps: tuple[TrajectoryStepExpectation, ...] = ()
    strict_order: bool = True
