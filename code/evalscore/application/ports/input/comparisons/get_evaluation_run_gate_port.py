from typing import Protocol
from uuid import UUID

from evalscore.domain.model.comparisons.gate import GateVerdict


class GetEvaluationRunGatePort(Protocol):
    """Check a COMPLETED run against the gate policy of its evaluation."""

    async def execute(self, run_id: UUID) -> GateVerdict:
        """Check a COMPLETED run against the gate policy of its evaluation."""
        ...
