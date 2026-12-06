"""Evaluation execution snapshots and lifecycle transitions."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.exceptions.invalid_run_transition_error import InvalidRunTransitionError


class EvaluationRunStatus(StrEnum):
    """Lifecycle states of an asynchronous evaluation run."""

    CREATED = "CREATED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


@dataclass
class EvaluationRun:
    """Immutable configuration snapshot and lifecycle for an asynchronous execution."""

    identifier: UUID
    evaluation_id: UUID
    snapshot: Evaluation
    status: EvaluationRunStatus
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    error: str | None = None
    case_snapshot: tuple[EvaluationCase, ...] = ()
    results: list["EvaluationResult"] = field(default_factory=list)

    def start(self, started_at: datetime) -> None:
        """Claim a newly created run for processing."""
        self._transition(EvaluationRunStatus.RUNNING)
        self.started_at = started_at

    def complete(self, finished_at: datetime) -> None:
        """Mark a running run as completed."""
        self._transition(EvaluationRunStatus.COMPLETED)
        self.finished_at = finished_at

    def fail(self, error: str, finished_at: datetime) -> None:
        """Mark a running run as failed without exposing provider internals."""
        self._transition(EvaluationRunStatus.FAILED)
        self.error = error
        self.finished_at = finished_at

    def cancel(self, finished_at: datetime) -> None:
        """Cancel work that has not reached a terminal state."""
        if self.status not in {EvaluationRunStatus.CREATED, EvaluationRunStatus.RUNNING}:
            raise InvalidRunTransitionError(self.status, EvaluationRunStatus.CANCELLED)
        self.status = EvaluationRunStatus.CANCELLED
        self.finished_at = finished_at

    def _transition(self, target: EvaluationRunStatus) -> None:
        transitions = {
            EvaluationRunStatus.CREATED: {EvaluationRunStatus.RUNNING},
            EvaluationRunStatus.RUNNING: {
                EvaluationRunStatus.COMPLETED,
                EvaluationRunStatus.FAILED,
            },
        }
        if target not in transitions.get(self.status, set()):
            raise InvalidRunTransitionError(self.status, target)
        self.status = target
