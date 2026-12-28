import asyncio
import logging
from collections.abc import Awaitable, Coroutine, Iterable
from typing import Any
from uuid import UUID

from evalscore.application.ports.input.evaluation_runs.process_next_evaluation_run_port import (
    ProcessNextEvaluationRunPort,
)
from evalscore.application.ports.output.evaluation_runs.evaluation_run_cancellation_port import (
    EvaluationRunCancellationPort,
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
from evalscore.application.ports.output.system.identifier_generator_port import (
    IdentifierGeneratorPort,
)
from evalscore.application.services.trace_replay import TraceReplay
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResult,
    EvaluationResultErrorCode,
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
from evalscore.domain.model.exceptions.target_invocation_error import TargetInvocationError
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace

_CANCELLATION_POLL_INTERVAL_SECONDS = 0.5

logger = logging.getLogger(__name__)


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
        cancellations: EvaluationRunCancellationPort,
        identifiers: IdentifierGeneratorPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._evaluation_run_repository = evaluation_run_repository
        self._target_invoker_resolver = target_invoker_resolver
        self._evaluation_engine = evaluation_engine
        self._availability = availability
        self._clock = clock
        self._cancellations = cancellations
        self._identifiers = identifiers

    async def execute(self, _: None = None) -> EvaluationRun | None:
        """Process the oldest available run and persist each normalized result."""
        evaluation_run = await self._evaluation_run_repository.claim_next_created(self._clock.now())
        if evaluation_run is None:
            return None
        if evaluation_run.status is EvaluationRunStatus.CREATED:
            evaluation_run.start(self._clock.now())
            await self._evaluation_run_repository.save(evaluation_run)
        cancellation = self._cancellations.register(evaluation_run.identifier)
        cancellation_monitor = asyncio.create_task(
            self._watch_persisted_cancellation(evaluation_run.identifier, cancellation)
        )
        try:
            target_invoker = await self._invoker(evaluation_run)
            evaluation_cases = evaluation_run.case_snapshot
            if not evaluation_cases:
                evaluation_cases = tuple(
                    await self._evaluation_repository.list_cases(evaluation_run.evaluation_id)
                )
            semaphore = asyncio.Semaphore(evaluation_run.snapshot.concurrency)
            await _run_all(
                self._process_case(
                    evaluation_run,
                    evaluation_case,
                    target_invoker,
                    semaphore,
                    cancellation,
                )
                for evaluation_case in evaluation_cases
            )
            if cancellation.is_set():
                return await self._cancelled_run(evaluation_run)
            evaluation_run.complete(self._clock.now())
            return await self._evaluation_run_repository.transition(
                evaluation_run, (EvaluationRunStatus.RUNNING,)
            )
        except EvaluationConfigurationUnavailableError as error:
            evaluation_run.fail(str(error), self._clock.now())
            return await self._evaluation_run_repository.transition(
                evaluation_run, (EvaluationRunStatus.RUNNING,)
            )
        except Exception as error:
            if cancellation.is_set():
                return await self._cancelled_run(evaluation_run)
            evaluation_run.fail("evaluation run failed", self._clock.now())
            await self._evaluation_run_repository.transition(
                evaluation_run, (EvaluationRunStatus.RUNNING,)
            )
            raise error
        finally:
            cancellation_monitor.cancel()
            await asyncio.gather(cancellation_monitor, return_exceptions=True)
            self._cancellations.unregister(evaluation_run.identifier)

    async def _invoker(self, run: EvaluationRun) -> TargetInvokerPort:
        if run.trace_inputs:
            (await self._availability.check(run.snapshot, include_target=False)).require_available()
            return TraceReplay(run.trace_inputs)
        (await self._availability.check(run.snapshot)).require_available()
        return self._target_invoker_resolver.resolve(run.snapshot)

    async def _cancelled_run(self, evaluation_run: EvaluationRun) -> EvaluationRun:
        """Return the cancellation that won the lifecycle transition race."""
        persisted_run = await self._evaluation_run_repository.find_by_id(evaluation_run.identifier)
        return persisted_run if persisted_run is not None else evaluation_run

    async def _watch_persisted_cancellation(
        self, run_id: UUID, cancellation: asyncio.Event
    ) -> None:
        """Observe a cancellation persisted by another application replica."""
        polling_failed = False
        while not cancellation.is_set():
            try:
                evaluation_run = await self._evaluation_run_repository.find_by_id(run_id)
            except Exception:
                if not polling_failed:
                    logger.exception("Failed to poll persisted cancellation for run '%s'.", run_id)
                    polling_failed = True
            else:
                polling_failed = False
                if evaluation_run is None or evaluation_run.status is EvaluationRunStatus.CANCELLED:
                    cancellation.set()
                    return
            await asyncio.sleep(_CANCELLATION_POLL_INTERVAL_SECONDS)

    async def _process_case(
        self,
        evaluation_run: EvaluationRun,
        evaluation_case: EvaluationCase,
        target_invoker: TargetInvokerPort,
        semaphore: asyncio.Semaphore,
        cancellation: asyncio.Event,
    ) -> None:
        for attempt in range(1, evaluation_run.snapshot.repetitions + 1):
            if cancellation.is_set():
                return
            async with semaphore:
                result = await self._evaluate_attempt(
                    evaluation_run, evaluation_case, target_invoker, attempt, cancellation
                )
            if result is None or cancellation.is_set():
                return
            await self._evaluation_run_repository.save_result(result)
            evaluation_run.results.append(result)

    async def _evaluate_attempt(
        self,
        evaluation_run: EvaluationRun,
        evaluation_case: EvaluationCase,
        target_invoker: TargetInvokerPort,
        attempt: int,
        cancellation: asyncio.Event,
    ) -> EvaluationResult | None:
        """Evaluate one attempt, recording provider failures as an errored result."""
        try:
            invocation = await _await_cancellable(
                target_invoker.invoke(
                    evaluation_run.snapshot,
                    evaluation_case,
                    cancellation,
                    prompt=evaluation_run.prompt_snapshot,
                ),
                cancellation,
            )
        except Exception as error:
            return self._errored_result(
                evaluation_run,
                evaluation_case,
                attempt,
                EvaluationResultErrorCode.TARGET_INVOCATION_ERROR,
                error,
                trace=error.trace if isinstance(error, TargetInvocationError) else None,
            )
        if invocation is None:
            return None
        try:
            result = await _await_cancellable(
                self._evaluation_engine.evaluate(
                    evaluation_run.identifier,
                    evaluation_run.snapshot,
                    evaluation_case,
                    invocation,
                    attempt,
                    cancellation,
                ),
                cancellation,
            )
        except Exception as error:
            result = self._errored_result(
                evaluation_run,
                evaluation_case,
                attempt,
                EvaluationResultErrorCode.EVALUATION_ENGINE_ERROR,
                error,
                output=invocation.output,
            )
        if result is None:
            return None
        result = result.with_trace(invocation.trace)
        if evaluation_case.kind is EvaluationCaseKind.TRAJECTORY:
            result = result.with_trajectory_check(
                check_trajectory(evaluation_case, invocation.trace)
            )
        return result

    def _errored_result(
        self,
        evaluation_run: EvaluationRun,
        evaluation_case: EvaluationCase,
        attempt: int,
        error_code: EvaluationResultErrorCode,
        error: Exception,
        output: str | None = None,
        trace: EvaluationTrace | None = None,
    ) -> EvaluationResult:
        logger.warning(
            "Run '%s' case '%s' attempt %d failed with %s.",
            evaluation_run.identifier,
            evaluation_case.identifier,
            attempt,
            error_code.value,
            exc_info=error,
        )
        return EvaluationResult.errored(
            identifier=self._identifiers.new(),
            run_id=evaluation_run.identifier,
            case_id=evaluation_case.identifier,
            attempt=attempt,
            scorecard=evaluation_run.snapshot.scorecard,
            error_code=error_code,
            error=error,
            created_at=self._clock.now(),
            output=output,
            trace=trace,
        )


async def _run_all(operations: Iterable[Coroutine[Any, Any, None]]) -> None:
    """Run case work concurrently and cancel every sibling as soon as one fails."""
    try:
        async with asyncio.TaskGroup() as group:
            for operation in operations:
                group.create_task(operation)
    except BaseExceptionGroup as failures:
        raise failures.exceptions[0] from failures


async def _await_cancellable[Result](
    operation: Awaitable[Result], cancellation: asyncio.Event
) -> Result | None:
    """Await one provider call and cancel its task when the run is cancelled."""
    if cancellation.is_set():
        if isinstance(operation, Coroutine):
            operation.close()
        return None
    operation_task = asyncio.ensure_future(operation)
    cancellation_task = asyncio.create_task(cancellation.wait())
    try:
        done, _ = await asyncio.wait(
            {operation_task, cancellation_task}, return_when=asyncio.FIRST_COMPLETED
        )
        if cancellation_task in done and cancellation.is_set():
            operation_task.cancel()
            await asyncio.gather(operation_task, return_exceptions=True)
            return None
        result = await operation_task
        return None if cancellation.is_set() else result
    finally:
        # Also reached when the enclosing task is cancelled, e.g. by a failing sibling.
        pending = [task for task in (operation_task, cancellation_task) if not task.done()]
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
