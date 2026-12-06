from copy import deepcopy
from uuid import UUID

from evalscore.application.commands.evaluations import UpdateEvaluationCommand
from evalscore.application.ports.input.evaluations.update_evaluation_port import (
    UpdateEvaluationPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.providers.evaluation_availability_port import (
    EvaluationAvailabilityPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.use_cases.evaluations.get_evaluation_use_case import GetEvaluationUseCase
from evalscore.domain.model.evaluations.evaluation import Evaluation


class UpdateEvaluationUseCase(UpdateEvaluationPort):
    """Replace mutable configuration of one evaluation definition."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        clock: ClockPort,
        availability: EvaluationAvailabilityPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._clock = clock
        self._availability = availability

    async def execute(self, evaluation_id: UUID, command: UpdateEvaluationCommand) -> Evaluation:
        """Persist the resolved updated configuration."""
        evaluation = await GetEvaluationUseCase(self._evaluation_repository).execute(evaluation_id)
        updated_evaluation = deepcopy(evaluation)
        updated_evaluation.update(
            name=command.name,
            description=command.description,
            target=command.target,
            evaluator=command.evaluator,
            repetitions=command.repetitions,
            concurrency=command.concurrency,
            updated_at=self._clock.now(),
        )
        (await self._availability.check(updated_evaluation)).require_available()
        return await self._evaluation_repository.save(updated_evaluation)
