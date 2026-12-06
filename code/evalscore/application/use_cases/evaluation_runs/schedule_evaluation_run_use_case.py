from copy import deepcopy
from uuid import UUID

from evalscore.application.ports.input.evaluation_runs.schedule_evaluation_run_port import (
    ScheduleEvaluationRunPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.ports.output.system.identifier_generator_port import (
    IdentifierGeneratorPort,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class ScheduleEvaluationRunUseCase(ScheduleEvaluationRunPort):
    """Create a durable run with an immutable evaluation configuration snapshot."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort,
        clock: ClockPort,
        identifier_generator: IdentifierGeneratorPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._evaluation_run_repository = evaluation_run_repository
        self._clock = clock
        self._identifier_generator = identifier_generator

    async def execute(self, evaluation_id: UUID) -> EvaluationRun:
        """Persist a created run that captures the current evaluation definition."""
        evaluation = await self._evaluation_repository.find_by_id(evaluation_id)
        if evaluation is None:
            raise EntityNotFoundError("evaluation", str(evaluation_id))
        evaluation_cases = await self._evaluation_repository.list_cases(evaluation.identifier)
        return await self._evaluation_run_repository.save(
            EvaluationRun(
                identifier=self._identifier_generator.new(),
                evaluation_id=evaluation.identifier,
                snapshot=deepcopy(evaluation),
                status=EvaluationRunStatus.CREATED,
                created_at=self._clock.now(),
                case_snapshot=tuple(
                    deepcopy(evaluation_case) for evaluation_case in evaluation_cases
                ),
            )
        )
