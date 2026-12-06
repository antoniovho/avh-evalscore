from typing import Protocol
from uuid import UUID

from evalscore.domain.model.evaluations.evaluation import Evaluation


class GetEvaluationPort(Protocol):
    """Inbound port for retrieving one evaluation definition."""

    async def execute(self, evaluation_id: UUID) -> Evaluation:
        """Return the requested evaluation."""
        ...
