from uuid import UUID

from evalscore.application.ports.input.evaluations.get_evaluation_port import GetEvaluationPort
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class GetEvaluationUseCase(GetEvaluationPort):
    """Retrieve one evaluation definition."""

    def __init__(self, evaluation_repository: EvaluationRepositoryPort) -> None:
        self._evaluation_repository = evaluation_repository

    async def execute(self, evaluation_id: UUID) -> Evaluation:
        """Return an evaluation or raise when it does not exist."""
        evaluation = await self._evaluation_repository.find_by_id(evaluation_id)
        if evaluation is None:
            raise EntityNotFoundError("evaluation", str(evaluation_id))
        return evaluation
