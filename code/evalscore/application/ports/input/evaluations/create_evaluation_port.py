from typing import Protocol

from evalscore.application.commands.evaluations import (
    CreateEvaluationCommand,
)
from evalscore.domain.model.evaluations.evaluation import Evaluation


class CreateEvaluationPort(Protocol):
    """Inbound port for creating an evaluation."""

    async def execute(self, command: CreateEvaluationCommand) -> Evaluation:
        """Create and return an evaluation."""
        ...
