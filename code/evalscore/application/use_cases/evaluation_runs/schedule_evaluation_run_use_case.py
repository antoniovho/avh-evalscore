from copy import deepcopy
from dataclasses import replace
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
from evalscore.application.services.prompt_resolution import PromptResolver
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.prompts.prompt_reference import PromptRef


class ScheduleEvaluationRunUseCase(ScheduleEvaluationRunPort):
    """Create a durable run with an immutable evaluation configuration snapshot."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort,
        clock: ClockPort,
        identifier_generator: IdentifierGeneratorPort,
        prompt_resolver: PromptResolver,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._evaluation_run_repository = evaluation_run_repository
        self._clock = clock
        self._identifier_generator = identifier_generator
        self._prompt_resolver = prompt_resolver

    async def execute(
        self, evaluation_id: UUID, prompt_ref: PromptRef | None = None
    ) -> EvaluationRun:
        """Persist a created run that captures the current evaluation definition."""
        evaluation = await self._evaluation_repository.find_by_id(evaluation_id)
        if evaluation is None:
            raise EntityNotFoundError("evaluation", str(evaluation_id))
        if prompt_ref is not None:
            evaluation = replace(evaluation, target=replace(evaluation.target, prompt=prompt_ref))
        evaluation_cases = await self._evaluation_repository.list_cases(evaluation.identifier)
        pinned = await self._prompt_resolver.pin(evaluation, evaluation_cases)
        return await self._evaluation_run_repository.save(
            EvaluationRun(
                identifier=self._identifier_generator.new(),
                evaluation_id=evaluation.identifier,
                snapshot=pinned.evaluation,
                status=EvaluationRunStatus.CREATED,
                created_at=self._clock.now(),
                case_snapshot=tuple(
                    deepcopy(evaluation_case) for evaluation_case in evaluation_cases
                ),
                prompt_snapshot=pinned.prompt_snapshot,
            )
        )
