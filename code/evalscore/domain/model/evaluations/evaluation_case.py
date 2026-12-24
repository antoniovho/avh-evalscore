"""Evaluation cases and their trajectory expectations."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.evaluation_trace import TraceStepKind


class EvaluationCaseKind(StrEnum):
    """Supported evaluation case shapes."""

    SINGLE_TURN = "SINGLE_TURN"
    MULTI_TURN = "MULTI_TURN"
    TRAJECTORY = "TRAJECTORY"


class EvaluationCaseField(StrEnum):
    """Case fields a metric can require, named as in the public API."""

    INPUT = "input"
    MESSAGES = "messages"
    EXPECTED_OUTPUT = "expectedOutput"
    TRAJECTORY = "trajectory"
    VARIABLES = "variables"
    CONTEXT = "context"
    RETRIEVAL_CONTEXT = "retrievalContext"
    EXPECTED_TOOLS = "expectedTools"
    TAGS = "tags"


@dataclass(frozen=True)
class ConversationMessage:
    """One message supplied to a multi-turn target."""

    role: str
    content: str

    def __post_init__(self) -> None:
        if self.role not in {"system", "user", "assistant", "tool"}:
            raise ValidationError("conversation message role is not supported")
        if not self.content.strip():
            raise ValidationError("conversation message content cannot be empty")


@dataclass(frozen=True)
class TrajectoryStepExpectation:
    """One named trace step that a trajectory case requires or forbids."""

    kind: TraceStepKind
    name: str

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValidationError("trajectory step name cannot be empty")


@dataclass(frozen=True)
class EvaluationCase:
    """A deterministic input and optional expected output for an evaluation."""

    identifier: UUID
    evaluation_id: UUID
    kind: EvaluationCaseKind
    input: str | None
    messages: tuple[ConversationMessage, ...]
    expected_output: str | None
    created_at: datetime
    updated_at: datetime
    expected_steps: tuple[TrajectoryStepExpectation, ...] = ()
    forbidden_steps: tuple[TrajectoryStepExpectation, ...] = ()
    strict_order: bool = True

    def __post_init__(self) -> None:
        if self.kind is EvaluationCaseKind.MULTI_TURN and not self.messages:
            raise ValidationError("a multi-turn evaluation case requires messages")
        if self.kind is not EvaluationCaseKind.MULTI_TURN and not self.input:
            raise ValidationError("a single input is required for this evaluation case")
        if self.kind is EvaluationCaseKind.TRAJECTORY:
            if not self.expected_steps and not self.forbidden_steps:
                raise ValidationError(
                    "a trajectory evaluation case requires expected or forbidden steps"
                )
            if self.messages:
                raise ValidationError(
                    "a trajectory evaluation case cannot define conversation messages"
                )
        elif self.expected_steps or self.forbidden_steps:
            raise ValidationError("only trajectory evaluation cases can define trajectory steps")

    def has_field(self, field: EvaluationCaseField) -> bool:
        """Return whether the case provides a non-empty value for ``field``."""
        values: dict[EvaluationCaseField, object] = {
            EvaluationCaseField.INPUT: self.input,
            EvaluationCaseField.MESSAGES: self.messages,
            EvaluationCaseField.EXPECTED_OUTPUT: self.expected_output,
            EvaluationCaseField.TRAJECTORY: self.expected_steps or self.forbidden_steps,
        }
        return bool(values.get(field))
