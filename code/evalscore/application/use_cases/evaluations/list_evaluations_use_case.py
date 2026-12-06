from evalscore.application.ports.input.evaluations.list_evaluations_port import ListEvaluationsPort
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.queries.evaluations import (
    EvaluationPage,
    ListEvaluationsQuery,
)


class ListEvaluationsUseCase(ListEvaluationsPort):
    """List evaluation definitions."""

    def __init__(self, evaluation_repository: EvaluationRepositoryPort) -> None:
        self._evaluation_repository = evaluation_repository

    async def execute(self, query: ListEvaluationsQuery) -> EvaluationPage:
        """Return one page of persisted evaluations."""
        return await self._evaluation_repository.find_page(query)
