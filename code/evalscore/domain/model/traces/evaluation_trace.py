"""Immutable domain models for target invocation traces."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from types import MappingProxyType

from evalscore.domain.model.exceptions.validation_error import ValidationError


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


@dataclass(frozen=True)
class EvaluationTrace:
    """Ordered execution evidence returned by one target invocation."""

    steps: tuple[TraceStep, ...]


@dataclass(frozen=True)
class TargetInvocationResult:
    """Normalized target output and optional provider execution trace."""

    output: str
    trace: EvaluationTrace | None = None

    def __post_init__(self) -> None:
        if not self.output.strip():
            raise ValidationError("target invocation output cannot be empty")
