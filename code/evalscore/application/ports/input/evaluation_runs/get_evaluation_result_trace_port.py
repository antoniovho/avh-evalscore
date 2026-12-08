from typing import Protocol
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult


class GetEvaluationResultTracePort(Protocol):
    """Inbound port for retrieving the complete evidence of one result attempt."""

    async def execute(self, run_id: UUID, result_id: UUID) -> EvaluationResult:
        """Return the complete persisted result of a run."""
        ...
