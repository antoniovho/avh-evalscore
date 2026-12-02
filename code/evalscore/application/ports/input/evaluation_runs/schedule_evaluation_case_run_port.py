from typing import Protocol
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRun,
)


class ScheduleEvaluationCaseRunPort(Protocol):
    """Inbound port for scheduling one evaluation case asynchronously."""

    async def execute(self, evaluation_id: UUID, case_id: UUID) -> EvaluationRun:
        """Snapshot one case and its evaluation configuration, then enqueue a run."""
        ...
