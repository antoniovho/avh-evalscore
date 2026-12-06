from typing import Protocol

from evalscore.application.commands.evaluations import (
    CreateEvaluationCaseCommand,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)


class CreateEvaluationCasePort(Protocol):
    """Inbound port for creating an evaluation case."""

    async def execute(self, command: CreateEvaluationCaseCommand) -> EvaluationCase:
        """Create and return an evaluation case."""
        ...
