from typing import Protocol

from evalscore.application.commands.evaluations import ImportEvaluationCasesCommand
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase


class ImportEvaluationCasesPort(Protocol):
    """Inbound port for appending many cases to an evaluation atomically."""

    async def execute(self, command: ImportEvaluationCasesCommand) -> list[EvaluationCase]:
        """Create every case or none of them and return the created cases."""
        ...
