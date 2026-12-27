from typing import Protocol
from uuid import UUID

from evalscore.domain.model.comparisons.gate_policy import GatePolicy


class GatePolicyRepositoryPort(Protocol):
    """Persistence contract for the gate policy of each evaluation."""

    async def find(self, evaluation_id: UUID) -> GatePolicy | None:
        """Find the gate policy of an evaluation."""
        ...

    async def save(self, policy: GatePolicy) -> GatePolicy:
        """Create or replace the gate policy of an evaluation."""
        ...

    async def delete(self, evaluation_id: UUID) -> bool:
        """Remove the gate policy of an evaluation; return whether one existed."""
        ...
