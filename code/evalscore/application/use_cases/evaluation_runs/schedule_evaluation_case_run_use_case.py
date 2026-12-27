from copy import deepcopy
from uuid import UUID

from evalscore.application.ports.input.evaluation_runs.schedule_evaluation_case_run_port import (
    ScheduleEvaluationCaseRunPort,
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


class ScheduleEvaluationCaseRunUseCase(ScheduleEvaluationCaseRunPort):
    """Create a durable run containing one immutable evaluation-case snapshot."""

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

    async def execute(self, evaluation_id: UUID, case_id: UUID) -> EvaluationRun:
        """Persist an asynchronous run restricted to the requested owned case."""
        evaluation = await self._evaluation_repository.find_by_id(evaluation_id)
        if evaluation is None:
            raise EntityNotFoundError("evaluation", str(evaluation_id))
        evaluation_case = await self._evaluation_repository.find_case_by_id(
            evaluation.identifier, case_id
        )
        if evaluation_case is None:
            raise EntityNotFoundError(
                "evaluation case", str(case_id), scope=f"evaluation '{evaluation_id}'"
            )
        pinned = await self._prompt_resolver.pin(evaluation, (evaluation_case,))
        return await self._evaluation_run_repository.save(
            EvaluationRun(
                identifier=self._identifier_generator.new(),
                evaluation_id=evaluation.identifier,
                snapshot=pinned.evaluation,
                status=EvaluationRunStatus.CREATED,
                created_at=self._clock.now(),
                case_snapshot=(deepcopy(evaluation_case),),
                prompt_snapshot=pinned.prompt_snapshot,
            )
        )
