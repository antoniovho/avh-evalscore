"""Immutable domain models for target invocation traces."""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from types import MappingProxyType

from evalscore.domain.model.exceptions.validation_error import ValidationError

MAX_TRACE_STEPS = 1000
TRUNCATION_MARKER = "…[truncated]"


def bound_text(value: str | None, max_chars: int) -> tuple[str | None, bool]:
    """Return text cut to ``max_chars`` with a visible marker, and whether it was cut."""
    if value is None or len(value) <= max_chars:
        return value, False
    return value[: max(max_chars - len(TRUNCATION_MARKER), 0)] + TRUNCATION_MARKER, True


class TraceStepKind(StrEnum):
    """The operation represented by a target execution trace step."""

    MODEL = "MODEL"
    TOOL = "TOOL"
    AGENT = "AGENT"


@dataclass(frozen=True)
class TraceStep:
    """One chronologically bounded model or tool interaction in a target trace."""

    kind: TraceStepKind
    input: str | None
    output: str | None
    started_at: datetime
    finished_at: datetime
    name: str | None = None
    metadata: Mapping[str, str] = field(default_factory=dict)
    truncated: bool = False

    def __post_init__(self) -> None:
        if self.name is not None and not self.name.strip():
            raise ValidationError("trace step name cannot be blank")
        if self.finished_at < self.started_at:
            raise ValidationError("trace step cannot finish before it starts")
        if any(not key or not isinstance(value, str) for key, value in self.metadata.items()):
            raise ValidationError(
                "trace step metadata must contain non-empty string keys and values"
            )
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))

    def bounded(self, max_chars: int) -> "TraceStep":
        """Return the step with input and output cut to ``max_chars``, flagging any cut."""
        step_input, input_cut = bound_text(self.input, max_chars)
        step_output, output_cut = bound_text(self.output, max_chars)
        if not (input_cut or output_cut):
            return self
        return replace(self, input=step_input, output=step_output, truncated=True)


@dataclass(frozen=True)
class EvaluationTrace:
    """Ordered execution evidence returned by one target invocation."""

    steps: tuple[TraceStep, ...]

    def __post_init__(self) -> None:
        if len(self.steps) > MAX_TRACE_STEPS:
            raise ValidationError(f"evaluation trace cannot exceed {MAX_TRACE_STEPS} steps")

    def bounded(self, max_chars: int) -> "EvaluationTrace":
        """Return the trace with every step bounded to ``max_chars``."""
        return EvaluationTrace(steps=tuple(step.bounded(max_chars) for step in self.steps))


@dataclass(frozen=True)
class TargetInvocationResult:
    """Normalized target output and optional provider execution trace."""

    output: str
    trace: EvaluationTrace | None = None

    def __post_init__(self) -> None:
        if not self.output.strip():
            raise ValidationError("target invocation output cannot be empty")
