from typing import Protocol

from evalscore.application.commands.comparisons import SetGatePolicyCommand
from evalscore.domain.model.comparisons.gate_policy import GatePolicy


class SetGatePolicyPort(Protocol):
    """Create or replace the gate policy of an evaluation."""

    async def execute(self, command: SetGatePolicyCommand) -> GatePolicy:
        """Create or replace the gate policy of an evaluation."""
        ...
