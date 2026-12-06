from uuid import UUID

from evalscore.application.ports.input.evaluations.get_evaluation_case_port import (
    GetEvaluationCasePort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class GetEvaluationCaseUseCase(GetEvaluationCasePort):
    """Retrieve one owned evaluation case."""

    def __init__(self, evaluation_repository: EvaluationRepositoryPort) -> None:
        self._evaluation_repository = evaluation_repository

    async def execute(self, evaluation_id: UUID, case_id: UUID) -> EvaluationCase:
        """Return the case or raise when it is not owned by the evaluation."""
        evaluation_case = await self._evaluation_repository.find_case_by_id(evaluation_id, case_id)
        if evaluation_case is None:
            raise EntityNotFoundError(
                "evaluation case", str(case_id), scope=f"evaluation '{evaluation_id}'"
            )
        return evaluation_case
