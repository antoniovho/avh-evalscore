import asyncio
from dataclasses import replace
from uuid import UUID

import pytest

from evalscore.application.use_cases.evaluation_runs.cancel_evaluation_run_use_case import (
    CancelEvaluationRunUseCase,
)
from evalscore.application.use_cases.evaluation_runs.get_evaluation_result_trace_use_case import (  # noqa: E501
    GetEvaluationResultTraceUseCase,
)
from evalscore.application.use_cases.evaluation_runs.get_evaluation_run_use_case import (
    GetEvaluationRunUseCase,
)
from evalscore.application.use_cases.evaluation_runs.process_next_evaluation_run_use_case import (
    ProcessNextEvaluationRunUseCase,
)
from evalscore.application.use_cases.evaluation_runs.schedule_evaluation_case_run_use_case import (
    ScheduleEvaluationCaseRunUseCase,
)
from evalscore.application.use_cases.evaluation_runs.schedule_evaluation_run_use_case import (
    ScheduleEvaluationRunUseCase,
)
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResultErrorCode,
    EvaluationResultStatus,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRunStatus,
    EvaluationRunSummary,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
    EvaluationCaseDetails,
    EvaluationCaseKind,
    TrajectoryStepExpectation,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.target_invocation_error import TargetInvocationError
from evalscore.domain.model.prompts.prompt_reference import PromptRef, PromptSource
from evalscore.domain.model.traces.evaluation_trace import (
    TargetInvocationResult,
    TraceStepKind,
)
from tests.mothers.application import (
    CASE_ID,
    EVALUATION_ID,
    FIXED_TIME,
    RUN_ID,
    AvailableEvaluationChecker,
    CountingIdentifiers,
    FixedClock,
    InMemoryEvaluationRepository,
    InMemoryEvaluationRunCancellationRegistry,
    InMemoryEvaluationRunRepository,
    SequenceIdentifiers,
    StaticTargetInvokerResolver,
    StubEvaluationEngine,
    StubTargetInvoker,
    TraceTargetInvoker,
    UnavailableEvaluationChecker,
    _a_created_evaluation_run,
    _an_evaluation,
    _an_evaluation_case,
)
from tests.mothers.evaluations import an_enriched_trace
from tests.mothers.prompts import (
    PROMPT_ID,
    InMemoryPromptRepository,
    a_local_prompt_snapshot,
    a_prompt_resolver,
    a_stored_prompt,
)

OTHER_CASE_ID = UUID("00000000-0000-0000-0000-000000000005")


class TestScheduleEvaluationRunUseCase:
    async def test_when_evaluation_exists_expect_immutable_snapshot_persisted(self) -> None:
        repository = InMemoryEvaluationRepository()
        evaluation = _an_evaluation(repetitions=1)
        await repository.save(evaluation)
        run_repository = InMemoryEvaluationRunRepository()
        use_case = ScheduleEvaluationRunUseCase(
            repository,
            run_repository,
            FixedClock(),
            SequenceIdentifiers([RUN_ID]),
            a_prompt_resolver(),
        )

        evaluation_run = await use_case.execute(EVALUATION_ID)
        evaluation.name = "Changed after scheduling"

        assert evaluation_run.identifier == RUN_ID
        assert evaluation_run.snapshot.name == "Customer support response quality"
        assert run_repository.runs[RUN_ID] == evaluation_run

    async def test_when_target_uses_local_prompt_expect_version_pinned_in_snapshot(self) -> None:
        repository = InMemoryEvaluationRepository()
        evaluation = _an_evaluation(repetitions=1)
        evaluation.target = replace(
            evaluation.target, prompt=PromptRef(PromptSource.LOCAL, str(PROMPT_ID))
        )
        await repository.save(evaluation)
        await repository.save_case(
            replace(
                _an_evaluation_case(),
                details=EvaluationCaseDetails(variables={"customerName": "Ana", "topic": "x"}),
            )
        )
        prompts = InMemoryPromptRepository()
        await a_stored_prompt(prompts, versions=2)
        use_case = ScheduleEvaluationRunUseCase(
            repository,
            InMemoryEvaluationRunRepository(),
            FixedClock(),
            SequenceIdentifiers([RUN_ID]),
            a_prompt_resolver(prompts),
        )

        evaluation_run = await use_case.execute(EVALUATION_ID)

        assert evaluation_run.snapshot.target.prompt.version == 2
        assert evaluation_run.prompt_snapshot.version == 2
        assert evaluation.target.prompt.version is None


class TestScheduleEvaluationCaseRunUseCase:
    async def test_when_case_belongs_to_evaluation_expect_single_case_snapshot(self) -> None:
        repository = InMemoryEvaluationRepository()
        evaluation = _an_evaluation(repetitions=1)
        evaluation_case = _an_evaluation_case()
        await repository.save(evaluation)
        await repository.save_case(evaluation_case)
        run_repository = InMemoryEvaluationRunRepository()
        use_case = ScheduleEvaluationCaseRunUseCase(
            repository,
            run_repository,
            FixedClock(),
            SequenceIdentifiers([RUN_ID]),
            a_prompt_resolver(),
        )

        evaluation_run = await use_case.execute(EVALUATION_ID, CASE_ID)

        assert evaluation_run.identifier == RUN_ID
        assert evaluation_run.case_snapshot == (evaluation_case,)

    async def test_when_case_is_not_owned_by_evaluation_expect_not_found_error(self) -> None:
        repository = InMemoryEvaluationRepository()
        await repository.save(_an_evaluation(repetitions=1))
        use_case = ScheduleEvaluationCaseRunUseCase(
            repository,
            InMemoryEvaluationRunRepository(),
            FixedClock(),
            SequenceIdentifiers([RUN_ID]),
            a_prompt_resolver(),
        )

        with pytest.raises(EntityNotFoundError) as raised:
            await use_case.execute(EVALUATION_ID, CASE_ID)

        assert str(raised.value) == (
            f"evaluation case '{CASE_ID}' was not found in evaluation '{EVALUATION_ID}'."
        )


class TestProcessNextEvaluationRunUseCase:
    async def test_when_pending_run_exists_expect_each_attempt_persisted_and_run_completed(
        self,
    ) -> None:
        evaluation = _an_evaluation(repetitions=2)
        evaluation_case = _an_evaluation_case()
        evaluation_repository = InMemoryEvaluationRepository()
        await evaluation_repository.save(evaluation)
        await evaluation_repository.save_case(evaluation_case)
        evaluation_run = _a_created_evaluation_run(evaluation)
        run_repository = InMemoryEvaluationRunRepository([evaluation_run])
        target_invoker = StubTargetInvoker()
        evaluation_engine = StubEvaluationEngine()
        use_case = ProcessNextEvaluationRunUseCase(
            evaluation_repository,
            run_repository,
            StaticTargetInvokerResolver(target_invoker),
            evaluation_engine,
            AvailableEvaluationChecker(),
            FixedClock(),
            InMemoryEvaluationRunCancellationRegistry(),
            CountingIdentifiers(),
        )

        processed_run = await use_case.execute()

        assert processed_run is evaluation_run
        assert processed_run.status is EvaluationRunStatus.COMPLETED
        assert target_invoker.invocations == 2
        assert len(run_repository.results) == 2
        assert [result.attempt for result in run_repository.results] == [1, 2]
        assert target_invoker.prompts == [None, None]

    async def test_when_run_has_prompt_snapshot_expect_it_passed_to_target(self) -> None:
        evaluation = _an_evaluation(repetitions=1)
        evaluation_repository = InMemoryEvaluationRepository()
        await evaluation_repository.save(evaluation)
        await evaluation_repository.save_case(_an_evaluation_case())
        snapshot = a_local_prompt_snapshot()
        evaluation_run = replace(_a_created_evaluation_run(evaluation), prompt_snapshot=snapshot)
        target_invoker = StubTargetInvoker()
        use_case = ProcessNextEvaluationRunUseCase(
            evaluation_repository,
            InMemoryEvaluationRunRepository([evaluation_run]),
            StaticTargetInvokerResolver(target_invoker),
            StubEvaluationEngine(),
            AvailableEvaluationChecker(),
            FixedClock(),
            InMemoryEvaluationRunCancellationRegistry(),
            CountingIdentifiers(),
        )

        await use_case.execute()

        assert target_invoker.prompts == [snapshot]

    async def test_when_trajectory_contains_forbidden_agent_expect_run_result_fails(self) -> None:
        evaluation = _an_evaluation(repetitions=1)
        trajectory_case = EvaluationCase(
            identifier=CASE_ID,
            evaluation_id=EVALUATION_ID,
            kind=EvaluationCaseKind.TRAJECTORY,
            input="Where is order ORD-123?",
            messages=(),
            expected_output=None,
            expected_steps=(TrajectoryStepExpectation(kind=TraceStepKind.TOOL, name="get_order"),),
            forbidden_steps=(
                TrajectoryStepExpectation(kind=TraceStepKind.AGENT, name="billing-specialist"),
            ),
            created_at=FIXED_TIME,
            updated_at=FIXED_TIME,
        )
        evaluation_repository = InMemoryEvaluationRepository()
        await evaluation_repository.save(evaluation)
        await evaluation_repository.save_case(trajectory_case)
        evaluation_run = _a_created_evaluation_run(evaluation)
        run_repository = InMemoryEvaluationRunRepository([evaluation_run])
        use_case = ProcessNextEvaluationRunUseCase(
            evaluation_repository,
            run_repository,
            StaticTargetInvokerResolver(TraceTargetInvoker()),
            StubEvaluationEngine(),
            AvailableEvaluationChecker(),
            FixedClock(),
            InMemoryEvaluationRunCancellationRegistry(),
            CountingIdentifiers(),
        )

        await use_case.execute()

        result = run_repository.results[0]
        assert result.passed is False
        assert result.score == 1.0
        assert result.trajectory_check is not None
        assert (
            result.trajectory_check.encountered_forbidden_steps == trajectory_case.forbidden_steps
        )

    async def test_when_revalidation_finds_unavailable_judge_expect_run_fails_without_invocation(
        self,
    ) -> None:
        evaluation = _an_evaluation(repetitions=1)
        evaluation_repository = InMemoryEvaluationRepository()
        await evaluation_repository.save(evaluation)
        evaluation_run = _a_created_evaluation_run(evaluation)
        run_repository = InMemoryEvaluationRunRepository([evaluation_run])
        target_invoker = StubTargetInvoker()
        use_case = ProcessNextEvaluationRunUseCase(
            evaluation_repository,
            run_repository,
            StaticTargetInvokerResolver(target_invoker),
            StubEvaluationEngine(),
            UnavailableEvaluationChecker(),
            FixedClock(),
            InMemoryEvaluationRunCancellationRegistry(),
            CountingIdentifiers(),
        )

        processed_run = await use_case.execute()

        assert target_invoker.invocations == 0
        assert evaluation_run.status is EvaluationRunStatus.FAILED
        assert processed_run is evaluation_run

    async def test_when_active_run_is_cancelled_expect_provider_work_stops_promptly(self) -> None:
        class BlockingTargetInvoker:
            def __init__(self) -> None:
                self.started = asyncio.Event()

            async def invoke(self, *_: object, **__: object) -> None:
                self.started.set()
                await asyncio.Event().wait()

        evaluation = _an_evaluation(repetitions=1)
        evaluation_repository = InMemoryEvaluationRepository()
        await evaluation_repository.save(evaluation)
        await evaluation_repository.save_case(_an_evaluation_case())
        evaluation_run = _a_created_evaluation_run(evaluation)
        run_repository = InMemoryEvaluationRunRepository([evaluation_run])
        target_invoker = BlockingTargetInvoker()
        cancellations = InMemoryEvaluationRunCancellationRegistry()
        processor = ProcessNextEvaluationRunUseCase(
            evaluation_repository,
            run_repository,
            StaticTargetInvokerResolver(target_invoker),
            StubEvaluationEngine(),
            AvailableEvaluationChecker(),
            FixedClock(),
            cancellations,
            CountingIdentifiers(),
        )

        processing = asyncio.create_task(processor.execute())
        await target_invoker.started.wait()
        cancelled = await CancelEvaluationRunUseCase(
            run_repository, FixedClock(), cancellations
        ).execute(RUN_ID)

        processed = await processing

        assert cancelled.status is EvaluationRunStatus.CANCELLED
        assert processed is cancelled
        assert run_repository.results == []

    async def test_when_another_replica_persists_cancellation_expect_worker_stops(self) -> None:
        class BlockingTargetInvoker:
            def __init__(self) -> None:
                self.started = asyncio.Event()

            async def invoke(self, *_: object, **__: object) -> None:
                self.started.set()
                await asyncio.Event().wait()

        evaluation = _an_evaluation(repetitions=1)
        evaluation_repository = InMemoryEvaluationRepository()
        await evaluation_repository.save(evaluation)
        await evaluation_repository.save_case(_an_evaluation_case())
        evaluation_run = _a_created_evaluation_run(evaluation)
        run_repository = InMemoryEvaluationRunRepository([evaluation_run])
        target_invoker = BlockingTargetInvoker()
        processor = ProcessNextEvaluationRunUseCase(
            evaluation_repository,
            run_repository,
            StaticTargetInvokerResolver(target_invoker),
            StubEvaluationEngine(),
            AvailableEvaluationChecker(),
            FixedClock(),
            InMemoryEvaluationRunCancellationRegistry(),
            CountingIdentifiers(),
        )

        processing = asyncio.create_task(processor.execute())
        await target_invoker.started.wait()
        evaluation_run.cancel(FIXED_TIME)
        await run_repository.save(evaluation_run)

        async with asyncio.timeout(1):
            processed = await processing

        assert processed is evaluation_run
        assert processed.status is EvaluationRunStatus.CANCELLED
        assert run_repository.results == []

    async def test_when_target_fails_for_one_case_expect_errored_attempts_and_run_completed(
        self,
    ) -> None:
        class FailingCaseTargetInvoker(StubTargetInvoker):
            async def invoke(self, evaluation, evaluation_case, cancellation, *, prompt=None):
                if evaluation_case.identifier == CASE_ID:
                    raise RuntimeError("target returned 503")
                return await super().invoke(evaluation, evaluation_case, cancellation)

        evaluation_run, run_repository = _a_two_case_run(repetitions=2)
        use_case = _a_processor(run_repository, FailingCaseTargetInvoker())

        processed_run = await use_case.execute()

        errored = [result for result in run_repository.results if result.case_id == CASE_ID]
        assert processed_run is evaluation_run
        assert processed_run.status is EvaluationRunStatus.COMPLETED
        assert EvaluationRunSummary.from_results(run_repository.results) == (
            EvaluationRunSummary(passed=2, errored=2)
        )
        assert processed_run.results == run_repository.results
        assert {result.run_id for result in run_repository.results} == {RUN_ID}
        assert {result.created_at for result in errored} == {FIXED_TIME}
        assert [result.attempt for result in errored] == [1, 2]
        assert {result.error_code for result in errored} == {
            EvaluationResultErrorCode.TARGET_INVOCATION_ERROR
        }
        assert {result.error_message for result in errored} == {"RuntimeError: target returned 503"}
        assert all(result.output is None for result in errored)

    async def test_when_target_fails_with_partial_trace_expect_errored_attempt_keeps_trace(
        self,
    ) -> None:
        partial_trace = an_enriched_trace()

        class TurnLimitTargetInvoker(StubTargetInvoker):
            async def invoke(self, evaluation, evaluation_case, cancellation, *, prompt=None):
                raise TargetInvocationError("agent reached 3 turns", partial_trace)

        evaluation_run = replace(
            _a_created_evaluation_run(_an_evaluation(repetitions=1)),
            case_snapshot=(_an_evaluation_case(),),
        )
        run_repository = InMemoryEvaluationRunRepository([evaluation_run])
        use_case = _a_processor(run_repository, TurnLimitTargetInvoker())

        await use_case.execute()

        (result,) = run_repository.results
        assert result.error_code is EvaluationResultErrorCode.TARGET_INVOCATION_ERROR
        assert result.error_message == "TargetInvocationError: agent reached 3 turns"
        assert result.trace == partial_trace

    async def test_when_attempt_is_evaluated_expect_providers_receive_run_snapshot_and_invocation(
        self, mocker
    ) -> None:
        evaluation_run = replace(
            _a_created_evaluation_run(_an_evaluation(repetitions=1)),
            case_snapshot=(_an_evaluation_case(),),
        )
        run_repository = InMemoryEvaluationRunRepository([evaluation_run])
        target_invoker = StubTargetInvoker()
        evaluation_engine = StubEvaluationEngine()
        invoke = mocker.spy(target_invoker, "invoke")
        evaluate = mocker.spy(evaluation_engine, "evaluate")
        use_case = _a_processor(run_repository, target_invoker, evaluation_engine=evaluation_engine)

        await use_case.execute()

        snapshot, evaluation_case, invoke_cancellation = invoke.call_args.args
        run_id, judged_snapshot, judged_case, invocation, attempt, evaluate_cancellation = (
            evaluate.call_args.args
        )
        assert snapshot is evaluation_run.snapshot
        assert evaluation_case == _an_evaluation_case()
        assert isinstance(invoke_cancellation, asyncio.Event)
        assert (run_id, judged_snapshot, judged_case, attempt) == (
            RUN_ID,
            evaluation_run.snapshot,
            evaluation_case,
            1,
        )
        assert invocation is invoke.spy_return
        assert evaluate_cancellation is invoke_cancellation

    async def test_when_judge_fails_expect_errored_attempt_with_target_evidence(self) -> None:
        class FailingEvaluationEngine(StubEvaluationEngine):
            async def evaluate(self, *_: object):
                raise TimeoutError("judge did not answer")

        evaluation_run, run_repository = _a_two_case_run(repetitions=1)
        use_case = _a_processor(
            run_repository, TraceTargetInvoker(), evaluation_engine=FailingEvaluationEngine()
        )

        await use_case.execute()

        assert evaluation_run.status is EvaluationRunStatus.COMPLETED
        assert len(run_repository.results) == 2
        result = run_repository.results[0]
        assert result.status is EvaluationResultStatus.ERROR
        assert result.error_code is EvaluationResultErrorCode.EVALUATION_ENGINE_ERROR
        assert result.error_message == "TimeoutError: judge did not answer"
        assert result.output == "The request was completed successfully."
        assert result.trace is not None

    async def test_when_persisting_a_result_fails_expect_sibling_work_cancelled_and_run_failed(
        self,
    ) -> None:
        class BlockingOtherCaseTargetInvoker(StubTargetInvoker):
            def __init__(self) -> None:
                super().__init__()
                self.other_case_started = asyncio.Event()
                self.other_case_cancelled = False

            async def invoke(self, evaluation, evaluation_case, cancellation, *, prompt=None):
                if evaluation_case.identifier == CASE_ID:
                    await self.other_case_started.wait()
                    return await super().invoke(evaluation, evaluation_case, cancellation)
                self.other_case_started.set()
                try:
                    await asyncio.Event().wait()
                except asyncio.CancelledError:
                    self.other_case_cancelled = True
                    raise

        class FailingResultRepository(InMemoryEvaluationRunRepository):
            async def save_result(self, result):
                raise RuntimeError("database unavailable")

        evaluation_run, _ = _a_two_case_run(repetitions=1)
        run_repository = FailingResultRepository([evaluation_run])
        target_invoker = BlockingOtherCaseTargetInvoker()
        cancellations = InMemoryEvaluationRunCancellationRegistry()
        use_case = _a_processor(run_repository, target_invoker, cancellations=cancellations)

        with pytest.raises(RuntimeError) as raised:
            async with asyncio.timeout(1):
                await use_case.execute()

        assert str(raised.value) == "database unavailable"
        assert target_invoker.other_case_cancelled is True
        assert evaluation_run.status is EvaluationRunStatus.FAILED
        assert cancellations.events == {}


class TestGetEvaluationRunUseCase:
    async def test_when_run_exists_expect_persisted_results_returned(self) -> None:
        evaluation = _an_evaluation(repetitions=1)
        evaluation_run = _a_created_evaluation_run(evaluation)
        run_repository = InMemoryEvaluationRunRepository([evaluation_run])
        result = await StubEvaluationEngine().evaluate(
            RUN_ID,
            evaluation,
            _an_evaluation_case(),
            TargetInvocationResult(output="A helpful answer"),
            1,
            asyncio.Event(),
        )
        await run_repository.save_result(result)

        retrieved_run = await GetEvaluationRunUseCase(run_repository).execute(RUN_ID)

        assert retrieved_run is evaluation_run
        assert retrieved_run.results == [result]

    async def test_when_run_does_not_exist_expect_not_found_error(self) -> None:
        use_case = GetEvaluationRunUseCase(InMemoryEvaluationRunRepository())

        with pytest.raises(EntityNotFoundError) as raised:
            await use_case.execute(RUN_ID)

        assert str(raised.value) == f"evaluation run '{RUN_ID}' was not found"


class TestGetEvaluationResultTraceUseCase:
    async def test_when_result_belongs_to_run_expect_complete_result(self) -> None:
        evaluation = _an_evaluation(repetitions=1)
        run_repository = InMemoryEvaluationRunRepository([_a_created_evaluation_run(evaluation)])
        result = await StubEvaluationEngine().evaluate(
            RUN_ID,
            evaluation,
            _an_evaluation_case(),
            TargetInvocationResult(output="x" * 60_000),
            1,
            asyncio.Event(),
        )
        await run_repository.save_result(result)

        found = await GetEvaluationResultTraceUseCase(run_repository).execute(
            RUN_ID, result.identifier
        )

        assert found is result

    async def test_when_run_does_not_exist_expect_run_not_found_error(self) -> None:
        use_case = GetEvaluationResultTraceUseCase(InMemoryEvaluationRunRepository())

        with pytest.raises(EntityNotFoundError) as raised:
            await use_case.execute(RUN_ID, OTHER_CASE_ID)

        assert str(raised.value) == f"evaluation run '{RUN_ID}' was not found"

    async def test_when_result_is_not_in_run_expect_scoped_not_found_error(self) -> None:
        evaluation = _an_evaluation(repetitions=1)
        run_repository = InMemoryEvaluationRunRepository([_a_created_evaluation_run(evaluation)])
        use_case = GetEvaluationResultTraceUseCase(run_repository)

        with pytest.raises(EntityNotFoundError) as raised:
            await use_case.execute(RUN_ID, OTHER_CASE_ID)

        assert str(raised.value) == (
            f"evaluation result '{OTHER_CASE_ID}' was not found in evaluation run '{RUN_ID}'."
        )


class TestEvaluationRunResultsAndCancellation:
    async def test_when_run_exists_expect_cancellation(self) -> None:
        evaluation = _an_evaluation(repetitions=1)
        evaluation_run = _a_created_evaluation_run(evaluation)
        run_repository = InMemoryEvaluationRunRepository([evaluation_run])
        result = await StubEvaluationEngine().evaluate(
            RUN_ID,
            evaluation,
            _an_evaluation_case(),
            TargetInvocationResult(output="A helpful answer"),
            1,
            asyncio.Event(),
        )
        await run_repository.save_result(result)

        cancelled = await CancelEvaluationRunUseCase(
            run_repository, FixedClock(), InMemoryEvaluationRunCancellationRegistry()
        ).execute(RUN_ID)

        assert cancelled.status is EvaluationRunStatus.CANCELLED


def _a_two_case_run(repetitions: int):
    evaluation = replace(_an_evaluation(repetitions=repetitions), concurrency=2)
    cases = (_an_evaluation_case(), replace(_an_evaluation_case(), identifier=OTHER_CASE_ID))
    evaluation_run = replace(_a_created_evaluation_run(evaluation), case_snapshot=cases)
    return evaluation_run, InMemoryEvaluationRunRepository([evaluation_run])


def _a_processor(
    run_repository,
    target_invoker,
    evaluation_engine=None,
    cancellations=None,
) -> ProcessNextEvaluationRunUseCase:
    return ProcessNextEvaluationRunUseCase(
        InMemoryEvaluationRepository(),
        run_repository,
        StaticTargetInvokerResolver(target_invoker),
        evaluation_engine or StubEvaluationEngine(),
        AvailableEvaluationChecker(),
        FixedClock(),
        cancellations or InMemoryEvaluationRunCancellationRegistry(),
        CountingIdentifiers(),
    )


async def test_when_run_overrides_prompt_expect_snapshot_only_change():
    repository = InMemoryEvaluationRepository()
    original = _an_evaluation(repetitions=1)
    original.target = replace(
        original.target, prompt=PromptRef(PromptSource.LOCAL, str(PROMPT_ID), 2)
    )
    await repository.save(original)
    prompts = InMemoryPromptRepository()
    await a_stored_prompt(prompts, versions=2)
    runs = InMemoryEvaluationRunRepository()
    use_case = ScheduleEvaluationRunUseCase(
        repository, runs, FixedClock(), SequenceIdentifiers([RUN_ID]), a_prompt_resolver(prompts)
    )
    requested = PromptRef(PromptSource.LOCAL, str(PROMPT_ID), 1)
    run = await use_case.execute(EVALUATION_ID, requested)
    assert run.prompt_snapshot.version == 1
    assert run.snapshot.target.prompt == requested
    assert (await repository.find_by_id(EVALUATION_ID)).target.prompt.version == 2
