"""Evaluation cases and their trajectory expectations."""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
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


MAX_CASE_VARIABLES = 100
MAX_CONTEXT_PASSAGES = 100
MAX_CONTEXT_PASSAGE_LENGTH = 50_000
MAX_EXPECTED_TOOLS = 100
MAX_TOOL_NAME_LENGTH = 255
MAX_CASE_TAGS = 50
MAX_TAG_LENGTH = 100
MAX_JSON_DEPTH = 32


@dataclass(frozen=True)
class ExpectedTool:
    """A tool the target is expected to call, optionally with its arguments."""

    name: str
    arguments: Mapping[str, object] | None = None

    def __post_init__(self) -> None:
        if not self.name or len(self.name) > MAX_TOOL_NAME_LENGTH:
            raise ValidationError(
                f"expected tool name must contain between 1 and {MAX_TOOL_NAME_LENGTH} characters"
            )
        if self.arguments is not None and not _is_json_value(self.arguments):
            raise ValidationError(
                "expected tool arguments must contain only finite JSON values nested at most "
                f"{MAX_JSON_DEPTH} levels deep"
            )


@dataclass(frozen=True)
class EvaluationCaseDetails:
    """Optional case data used by targets, context-aware metrics, and organisation."""

    variables: Mapping[str, object] = field(default_factory=dict)
    context: tuple[str, ...] = ()
    retrieval_context: tuple[str, ...] = ()
    expected_tools: tuple[ExpectedTool, ...] = ()
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if len(self.variables) > MAX_CASE_VARIABLES:
            raise ValidationError(f"a case can define at most {MAX_CASE_VARIABLES} variables")
        if not _is_json_value(self.variables):
            raise ValidationError(
                "case variables must contain only finite JSON values nested at most "
                f"{MAX_JSON_DEPTH} levels deep"
            )
        _validate_passages("context", self.context)
        _validate_passages("retrieval context", self.retrieval_context)
        if len(self.expected_tools) > MAX_EXPECTED_TOOLS:
            raise ValidationError(f"a case can define at most {MAX_EXPECTED_TOOLS} expected tools")
        if len(self.tags) > MAX_CASE_TAGS:
            raise ValidationError(f"a case can define at most {MAX_CASE_TAGS} tags")
        if any(not tag or len(tag) > MAX_TAG_LENGTH for tag in self.tags):
            raise ValidationError(
                f"case tags must contain between 1 and {MAX_TAG_LENGTH} characters"
            )
        if len(set(self.tags)) != len(self.tags):
            raise ValidationError("case tags must be unique")


def _is_json_value(value: object) -> bool:
    """Return whether ``value`` is standard JSON (no NaN or infinity) within the depth limit.

    The walk is iterative so hostile nesting is rejected instead of exhausting the stack.
    """
    pending: list[tuple[object, int]] = [(value, 1)]
    while pending:
        current, depth = pending.pop()
        if current is None or isinstance(current, (str, bool, int)):
            continue
        if isinstance(current, float):
            if not math.isfinite(current):
                return False
            continue
        if depth > MAX_JSON_DEPTH:
            return False
        if isinstance(current, Mapping):
            if not all(isinstance(key, str) for key in current):
                return False
            pending.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, (list, tuple)):
            pending.extend((item, depth + 1) for item in current)
        else:
            return False
    return True


def _validate_passages(name: str, passages: tuple[str, ...]) -> None:
    if len(passages) > MAX_CONTEXT_PASSAGES:
        raise ValidationError(f"a case can define at most {MAX_CONTEXT_PASSAGES} {name} passages")
    if any(not passage or len(passage) > MAX_CONTEXT_PASSAGE_LENGTH for passage in passages):
        raise ValidationError(
            f"{name} passages must contain between 1 and {MAX_CONTEXT_PASSAGE_LENGTH} characters"
        )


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
    details: EvaluationCaseDetails = field(default_factory=EvaluationCaseDetails)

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
            EvaluationCaseField.VARIABLES: self.details.variables,
            EvaluationCaseField.CONTEXT: self.details.context,
            EvaluationCaseField.RETRIEVAL_CONTEXT: self.details.retrieval_context,
            EvaluationCaseField.EXPECTED_TOOLS: self.details.expected_tools,
            EvaluationCaseField.TAGS: self.details.tags,
        }
        return bool(values.get(field))
