"""Immutable external evidence, independent of target configuration."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace


@dataclass(frozen=True)
class ImportedTrace:
    identifier: UUID
    trace_id: str
    session_id: str | None
    output: str
    trace: EvaluationTrace
    created_at: datetime

    def __post_init__(self) -> None:
        for value in (self.trace_id, self.session_id):
            if value is not None and (not value.strip() or len(value) > 255):
                raise ValidationError("trace and session identifiers require 1–255 characters")
        if not self.trace.steps:
            raise ValidationError("an imported trace requires at least one step")


@dataclass(frozen=True)
class TraceRunInput:
    case_id: UUID
    imported_trace_id: UUID
    output: str
    trace: EvaluationTrace
