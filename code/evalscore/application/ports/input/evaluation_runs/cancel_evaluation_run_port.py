from typing import Protocol
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRun,
)


class CancelEvaluationRunPort(Protocol):
    """Inbound port for cancelling a pending or running evaluation run."""

    async def execute(self, run_id: UUID) -> EvaluationRun:
        """Cancel and return the requested run."""
        ...
