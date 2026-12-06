from evalscore.application.ports.input.evaluation_runs.list_evaluation_case_runs_port import (
    ListEvaluationCaseRunsPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.queries.evaluation_runs import (
    EvaluationRunPage,
    ListEvaluationCaseRunsQuery,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class ListEvaluationCaseRunsUseCase(ListEvaluationCaseRunsPort):
    """List durable runs whose immutable snapshot contains one owned case."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._evaluation_run_repository = evaluation_run_repository

    async def execute(self, query: ListEvaluationCaseRunsQuery) -> EvaluationRunPage:
        """Return one page after validating the case belongs to the evaluation."""
        evaluation_case = await self._evaluation_repository.find_case_by_id(
            query.evaluation_id, query.case_id
        )
        if evaluation_case is None:
            raise EntityNotFoundError(
                "evaluation case", str(query.case_id), scope=f"evaluation '{query.evaluation_id}'"
            )
        return await self._evaluation_run_repository.find_page(query)
