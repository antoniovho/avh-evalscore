from typing import Protocol
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRun,
)


class GetEvaluationRunPort(Protocol):
    """Inbound port for retrieving one durable evaluation run and its results."""

    async def execute(self, run_id: UUID) -> EvaluationRun:
        """Return the requested evaluation run."""
        ...
