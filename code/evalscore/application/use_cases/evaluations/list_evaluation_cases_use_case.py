from evalscore.application.ports.input.evaluations.list_evaluation_cases_port import (
    ListEvaluationCasesPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.queries.evaluations import (
    EvaluationCasePage,
    ListEvaluationCasesQuery,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class ListEvaluationCasesUseCase(ListEvaluationCasesPort):
    """List owned cases of one evaluation."""

    def __init__(self, evaluation_repository: EvaluationRepositoryPort) -> None:
        self._evaluation_repository = evaluation_repository

    async def execute(self, query: ListEvaluationCasesQuery) -> EvaluationCasePage:
        """Return a page after asserting that the evaluation exists."""
        evaluation = await self._evaluation_repository.find_by_id(query.evaluation_id)
        if evaluation is None:
            raise EntityNotFoundError("evaluation", str(query.evaluation_id))
        return await self._evaluation_repository.find_cases_page(query)
