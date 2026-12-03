"""Manage cooperative cancellation signals for evaluation runs."""

import asyncio
from typing import Protocol
from uuid import UUID


class EvaluationRunCancellationPort(Protocol):
    """Manage process-local cancellation signals for running evaluation runs."""

    def register(self, run_id: UUID) -> asyncio.Event:
        """Register and return the signal for a run claimed by this process."""
        ...

    def unregister(self, run_id: UUID) -> None:
        """Remove the signal after processing has stopped."""
        ...

    def request_cancellation(self, run_id: UUID) -> None:
        """Signal cancellation when this process owns the specified run."""
        ...
