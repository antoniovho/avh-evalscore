from typing import Protocol
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRun,
)


class ScheduleEvaluationRunPort(Protocol):
    """Inbound port for scheduling an asynchronous evaluation run."""

    async def execute(self, evaluation_id: UUID) -> EvaluationRun:
        """Snapshot an evaluation and enqueue its run."""
        ...
