from typing import Protocol
from uuid import UUID

from evalscore.application.commands.evaluations import (
    UpdateEvaluationCommand,
)
from evalscore.domain.model.evaluations.evaluation import Evaluation


class UpdateEvaluationPort(Protocol):
    """Inbound port for replacing mutable evaluation configuration."""

    async def execute(self, evaluation_id: UUID, command: UpdateEvaluationCommand) -> Evaluation:
        """Update and return the requested evaluation."""
        ...
