from dataclasses import replace
from uuid import UUID

from evalscore.application.commands.evaluations import UpdateEvaluationCaseCommand
from evalscore.application.ports.input.evaluations.update_evaluation_case_port import (
    UpdateEvaluationCasePort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.use_cases.evaluations.get_evaluation_case_use_case import (
    GetEvaluationCaseUseCase,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)


class UpdateEvaluationCaseUseCase(UpdateEvaluationCasePort):
    """Replace mutable content of one owned evaluation case."""

    def __init__(self, evaluation_repository: EvaluationRepositoryPort, clock: ClockPort) -> None:
        self._evaluation_repository = evaluation_repository
        self._clock = clock

    async def execute(
        self, evaluation_id: UUID, case_id: UUID, command: UpdateEvaluationCaseCommand
    ) -> EvaluationCase:
        """Persist a validated replacement while retaining identity and creation time."""
        evaluation_case = await GetEvaluationCaseUseCase(self._evaluation_repository).execute(
            evaluation_id, case_id
        )
        updated_case = replace(
            evaluation_case,
            kind=command.kind,
            input=command.input,
            messages=command.messages,
            expected_output=command.expected_output,
            updated_at=self._clock.now(),
            expected_steps=command.expected_steps,
            forbidden_steps=command.forbidden_steps,
            strict_order=command.strict_order,
            details=command.details,
        )
        return await self._evaluation_repository.save_case(updated_case)
