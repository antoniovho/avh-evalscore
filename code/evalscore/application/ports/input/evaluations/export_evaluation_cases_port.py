from typing import Protocol
from uuid import UUID

from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase


class ExportEvaluationCasesPort(Protocol):
    """Inbound port for reading every case owned by an evaluation."""

    async def execute(self, evaluation_id: UUID) -> list[EvaluationCase]:
        """Return all owned cases in creation order."""
        ...
