from typing import Protocol
from uuid import UUID

from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline


class EvaluationBaselineRepositoryPort(Protocol):
    """Persistence contract for the baseline run of each evaluation."""

    async def find(self, evaluation_id: UUID) -> EvaluationBaseline | None:
        """Find the baseline of an evaluation."""
        ...

    async def save(self, baseline: EvaluationBaseline) -> EvaluationBaseline:
        """Create or replace the baseline of an evaluation."""
        ...

    async def delete(self, evaluation_id: UUID) -> bool:
        """Remove the baseline of an evaluation; return whether one existed."""
        ...
