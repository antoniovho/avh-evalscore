from evalscore.application.ports.input.evaluation_runs.list_evaluation_runs_port import (
    ListEvaluationRunsPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.queries.evaluation_runs import (
    EvaluationRunPage,
    ListEvaluationRunsQuery,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class ListEvaluationRunsUseCase(ListEvaluationRunsPort):
    """List durable runs of an evaluation suite."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._evaluation_run_repository = evaluation_run_repository

    async def execute(self, query: ListEvaluationRunsQuery) -> EvaluationRunPage:
        """Return one page after asserting that the evaluation exists."""
        evaluation = await self._evaluation_repository.find_by_id(query.evaluation_id)
        if evaluation is None:
            raise EntityNotFoundError("evaluation", str(query.evaluation_id))
        return await self._evaluation_run_repository.find_page(query)
