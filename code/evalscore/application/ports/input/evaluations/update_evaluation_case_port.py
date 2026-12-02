from typing import Protocol
from uuid import UUID

from evalscore.application.commands.evaluations import (
    UpdateEvaluationCaseCommand,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)


class UpdateEvaluationCasePort(Protocol):
    """Inbound port for replacing mutable evaluation-case content."""

    async def execute(
        self, evaluation_id: UUID, case_id: UUID, command: UpdateEvaluationCaseCommand
    ) -> EvaluationCase:
        """Update and return the requested owned case."""
        ...
