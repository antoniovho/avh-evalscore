import asyncio

from evalscore.application.ports.input.evaluation_runs.process_next_evaluation_run_port import (
    ProcessNextEvaluationRunPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.providers.evaluation_availability_port import (
    EvaluationAvailabilityPort,
)
from evalscore.application.ports.output.providers.evaluation_engine_port import EvaluationEnginePort
from evalscore.application.ports.output.providers.target_invoker_port import TargetInvokerPort
from evalscore.application.ports.output.providers.target_invoker_resolver_port import (
    TargetInvokerResolverPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResult,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.evaluation_runs.trajectory_checker import check_trajectory
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
    EvaluationCaseKind,
)
from evalscore.domain.model.exceptions.evaluation_configuration_unavailable_error import (
    EvaluationConfigurationUnavailableError,
)


class ProcessNextEvaluationRunUseCase(ProcessNextEvaluationRunPort):
    """Claim and process one durable run without retaining HTTP request state."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort,
        target_invoker_resolver: TargetInvokerResolverPort,
        evaluation_engine: EvaluationEnginePort,
        availability: EvaluationAvailabilityPort,
        clock: ClockPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._evaluation_run_repository = evaluation_run_repository
        self._target_invoker_resolver = target_invoker_resolver
        self._evaluation_engine = evaluation_engine
        self._availability = availability
        self._clock = clock

    async def execute(self, _: None = None) -> EvaluationRun | None:
        """Process the oldest available run and persist each normalized result."""
        evaluation_run = await self._evaluation_run_repository.claim_next_created(self._clock.now())
        if evaluation_run is None:
            return None
        if evaluation_run.status is EvaluationRunStatus.CREATED:
            evaluation_run.start(self._clock.now())
            await self._evaluation_run_repository.save(evaluation_run)
        try:
            (await self._availability.check(evaluation_run.snapshot)).require_available()
            target_invoker = self._target_invoker_resolver.resolve(evaluation_run.snapshot)
            evaluation_cases = evaluation_run.case_snapshot
            if not evaluation_cases:
                evaluation_cases = tuple(
                    await self._evaluation_repository.list_cases(evaluation_run.evaluation_id)
                )
            semaphore = asyncio.Semaphore(evaluation_run.snapshot.concurrency)
            await asyncio.gather(
                *(
                    self._process_case(
                        evaluation_run,
                        evaluation_case,
                        target_invoker,
                        self._evaluation_engine,
                        semaphore,
                    )
                    for evaluation_case in evaluation_cases
                )
            )
            persisted_run = await self._evaluation_run_repository.find_by_id(
                evaluation_run.identifier
            )
            if persisted_run is not None and persisted_run.status is EvaluationRunStatus.CANCELLED:
                return persisted_run
            evaluation_run.complete(self._clock.now())
        except EvaluationConfigurationUnavailableError as error:
            evaluation_run.fail(str(error), self._clock.now())
            return await self._evaluation_run_repository.save(evaluation_run)
        except Exception as error:
            evaluation_run.fail("evaluation run failed", self._clock.now())
            await self._evaluation_run_repository.save(evaluation_run)
            raise error
        return await self._evaluation_run_repository.save(evaluation_run)

    async def _process_case(
        self,
        evaluation_run: EvaluationRun,
        evaluation_case: EvaluationCase,
        target_invoker: TargetInvokerPort,
        evaluation_engine: EvaluationEnginePort,
        semaphore: asyncio.Semaphore,
    ) -> None:
        for attempt in range(1, evaluation_run.snapshot.repetitions + 1):
            async with semaphore:
                invocation = await target_invoker.invoke(evaluation_run.snapshot, evaluation_case)
                result: EvaluationResult = await evaluation_engine.evaluate(
                    evaluation_run.identifier,
                    evaluation_run.snapshot,
                    evaluation_case,
                    invocation.output,
                    attempt,
                )
            result_with_evidence = result.with_trace(invocation.trace)
            if evaluation_case.kind is EvaluationCaseKind.TRAJECTORY:
                result_with_evidence = result_with_evidence.with_trajectory_check(
                    check_trajectory(evaluation_case, invocation.trace)
                )
            await self._evaluation_run_repository.save_result(result_with_evidence)
            evaluation_run.results.append(result_with_evidence)
