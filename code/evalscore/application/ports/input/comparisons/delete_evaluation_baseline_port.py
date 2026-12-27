from typing import Protocol
from uuid import UUID


class DeleteEvaluationBaselinePort(Protocol):
    """Clear the baseline of an evaluation."""

    async def execute(self, evaluation_id: UUID) -> None:
        """Clear the baseline of an evaluation."""
        ...
