from typing import Protocol
from uuid import UUID

from evalscore.domain.model.reliability.reliability import RunReliability


class GetEvaluationRunReliabilityPort(Protocol):
    """GetEvaluationRunReliability application boundary."""

    async def execute(self, run_id: UUID, k: int = 1) -> RunReliability: ...
