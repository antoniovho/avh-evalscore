from uuid import UUID

from evalscore.application.ports.input.evaluations.export_evaluation_cases_port import (
    ExportEvaluationCasesPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class ExportEvaluationCasesUseCase(ExportEvaluationCasesPort):
    """Read every case of an existing evaluation for export."""

    def __init__(self, evaluation_repository: EvaluationRepositoryPort) -> None:
        self._evaluation_repository = evaluation_repository

    async def execute(self, evaluation_id: UUID) -> list[EvaluationCase]:
        """Return owned cases in creation order, or fail when the evaluation is missing."""
        if await self._evaluation_repository.find_by_id(evaluation_id) is None:
            raise EntityNotFoundError("evaluation", str(evaluation_id))
        return await self._evaluation_repository.list_cases(evaluation_id)
