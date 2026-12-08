from uuid import UUID

from evalscore.application.ports.input.evaluation_runs.get_evaluation_run_port import (
    GetEvaluationRunPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRun,
    EvaluationRunSummary,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class GetEvaluationRunUseCase(GetEvaluationRunPort):
    """Retrieve a durable evaluation run together with its persisted results."""

    def __init__(
        self, evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort
    ) -> None:
        self._evaluation_run_repository = evaluation_run_repository

    async def execute(self, run_id: UUID) -> EvaluationRun:
        """Return the run and immutable results or raise when it does not exist."""
        evaluation_run = await self._evaluation_run_repository.find_by_id(run_id)
        if evaluation_run is None:
            raise EntityNotFoundError("evaluation run", str(run_id))
        evaluation_run.results = await self._evaluation_run_repository.list_results(run_id)
        evaluation_run.summary = EvaluationRunSummary.from_results(evaluation_run.results)
        return evaluation_run
