"""In-process registry for cooperative evaluation-run cancellation."""

import asyncio
from uuid import UUID

from evalscore.application.ports.output.evaluation_runs.evaluation_run_cancellation_port import (
    EvaluationRunCancellationPort,
)


class EvaluationRunCancellationRegistry(EvaluationRunCancellationPort):
    """Store cancellation signals for evaluation runs owned by this process."""

    def __init__(self) -> None:
        self._events: dict[UUID, asyncio.Event] = {}

    def register(self, run_id: UUID) -> asyncio.Event:
        """Return the cancellation signal for a claimed run."""
        event = asyncio.Event()
        self._events[run_id] = event
        return event

    def unregister(self, run_id: UUID) -> None:
        """Remove the control channel after a run has finished."""
        self._events.pop(run_id, None)

    def request_cancellation(self, run_id: UUID) -> None:
        """Signal the active run when it is owned by this process."""
        event = self._events.get(run_id)
        if event is not None:
            event.set()
