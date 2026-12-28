"""Evaluation execution snapshots and lifecycle transitions."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResult,
    EvaluationResultStatus,
)
from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.exceptions.invalid_run_transition_error import InvalidRunTransitionError
from evalscore.domain.model.prompts.prompt_reference import PromptSnapshot
from evalscore.domain.model.traces.imported_trace import TraceRunInput


class EvaluationRunStatus(StrEnum):
    """Lifecycle states of an asynchronous evaluation run."""

    CREATED = "CREATED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class EvaluationRunSummary:
    """Outcome counts of the result attempts persisted for a run."""

    passed: int = 0
    failed: int = 0
    errored: int = 0

    @property
    def total(self) -> int:
        """Return the number of persisted attempts."""
        return self.passed + self.failed + self.errored

    @classmethod
    def from_results(cls, results: Iterable[EvaluationResult]) -> "EvaluationRunSummary":
        """Count the outcomes of loaded result attempts."""
        counts = dict.fromkeys(EvaluationResultStatus, 0)
        for result in results:
            counts[result.status] += 1
        return cls(
            passed=counts[EvaluationResultStatus.PASSED],
            failed=counts[EvaluationResultStatus.FAILED],
            errored=counts[EvaluationResultStatus.ERROR],
        )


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
    summary: EvaluationRunSummary | None = None
    prompt_snapshot: PromptSnapshot | None = None
    trace_inputs: tuple[TraceRunInput, ...] = ()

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
