from typing import Protocol
from uuid import UUID

from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline


class GetEvaluationBaselinePort(Protocol):
    """Return the baseline of an evaluation."""

    async def execute(self, evaluation_id: UUID) -> EvaluationBaseline:
        """Return the baseline of an evaluation."""
        ...
