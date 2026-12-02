from uuid import UUID

from evalscore.application.ports.input.evaluation_runs.cancel_evaluation_run_port import (
    CancelEvaluationRunPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class CancelEvaluationRunUseCase(CancelEvaluationRunPort):
    """Cancel a durable run while it is still pending or executing."""

    def __init__(
        self,
        evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort,
        clock: ClockPort,
    ) -> None:
        self._evaluation_run_repository = evaluation_run_repository
        self._clock = clock

    async def execute(self, run_id: UUID) -> EvaluationRun:
        """Transition the run to cancelled and persist that state."""
        evaluation_run = await self._evaluation_run_repository.find_by_id(run_id)
        if evaluation_run is None:
            raise EntityNotFoundError("evaluation run", str(run_id))
        evaluation_run.cancel(self._clock.now())
        return await self._evaluation_run_repository.save(evaluation_run)
