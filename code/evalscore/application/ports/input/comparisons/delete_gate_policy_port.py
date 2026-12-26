from typing import Protocol
from uuid import UUID


class DeleteGatePolicyPort(Protocol):
    """Remove the gate policy of an evaluation."""

    async def execute(self, evaluation_id: UUID) -> None:
        """Remove the gate policy of an evaluation."""
        ...
