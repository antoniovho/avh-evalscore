from typing import Protocol
from uuid import UUID

from evalscore.domain.model.comparisons.gate_policy import GatePolicy


class GetGatePolicyPort(Protocol):
    """Return the gate policy of an evaluation."""

    async def execute(self, evaluation_id: UUID) -> GatePolicy:
        """Return the gate policy of an evaluation."""
        ...
