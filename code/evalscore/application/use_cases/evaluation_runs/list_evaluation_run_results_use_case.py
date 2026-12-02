from evalscore.application.ports.input.evaluation_runs.list_evaluation_run_results_port import (
    ListEvaluationRunResultsPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.queries.evaluation_runs import (
    EvaluationResultPage,
    ListEvaluationRunResultsQuery,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.validation_error import ValidationError


class ListEvaluationRunResultsUseCase(ListEvaluationRunResultsPort):
    """List immutable results of one durable evaluation run."""

    def __init__(
        self, evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort
    ) -> None:
        self._evaluation_run_repository = evaluation_run_repository

    async def execute(self, query: ListEvaluationRunResultsQuery) -> EvaluationResultPage:
        """Return a page after asserting that the run exists."""
        evaluation_run = await self._evaluation_run_repository.find_by_id(query.run_id)
        if evaluation_run is None:
            raise EntityNotFoundError("evaluation run", str(query.run_id))
        if (
            query.min_score is not None
            and query.max_score is not None
            and query.min_score > query.max_score
        ):
            raise ValidationError("min_score cannot be greater than max_score")
        return await self._evaluation_run_repository.find_results_page(query)
