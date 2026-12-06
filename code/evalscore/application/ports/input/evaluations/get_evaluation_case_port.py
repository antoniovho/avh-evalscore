from typing import Protocol
from uuid import UUID

from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)


class GetEvaluationCasePort(Protocol):
    """Inbound port for retrieving one case within an evaluation."""

    async def execute(self, evaluation_id: UUID, case_id: UUID) -> EvaluationCase:
        """Return the requested owned case."""
        ...
