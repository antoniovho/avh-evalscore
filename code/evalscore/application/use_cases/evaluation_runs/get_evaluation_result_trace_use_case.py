from uuid import UUID

from evalscore.application.ports.input.evaluation_runs.get_evaluation_result_trace_port import (
    GetEvaluationResultTracePort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class GetEvaluationResultTraceUseCase(GetEvaluationResultTracePort):
    """Retrieve the complete output and traces persisted for one result attempt."""

    def __init__(
        self, evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort
    ) -> None:
        self._evaluation_run_repository = evaluation_run_repository

    async def execute(self, run_id: UUID, result_id: UUID) -> EvaluationResult:
        """Return the result or raise when the run or its result does not exist."""
        if await self._evaluation_run_repository.find_by_id(run_id) is None:
            raise EntityNotFoundError("evaluation run", str(run_id))
        result = await self._evaluation_run_repository.find_result(run_id, result_id)
        if result is None:
            raise EntityNotFoundError(
                "evaluation result", str(result_id), scope=f"evaluation run '{run_id}'"
            )
        return result
