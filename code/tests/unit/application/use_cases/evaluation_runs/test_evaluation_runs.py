import asyncio

import pytest

from evalscore.application.use_cases.evaluation_runs.cancel_evaluation_run_use_case import (
    CancelEvaluationRunUseCase,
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
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
    EvaluationCaseKind,
    TrajectoryStepExpectation,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.traces.evaluation_trace import (
    TraceStepKind,
)
from tests.mothers.application import (
    CASE_ID,
    EVALUATION_ID,
    FIXED_TIME,
    RUN_ID,
    AvailableEvaluationChecker,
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
        )

        evaluation_run = await use_case.execute(EVALUATION_ID)
        evaluation.name = "Changed after scheduling"

        assert evaluation_run.identifier == RUN_ID
        assert evaluation_run.snapshot.name == "Customer support response quality"
        assert run_repository.runs[RUN_ID] == evaluation_run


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
        )

        processed_run = await use_case.execute()

        assert processed_run is evaluation_run
        assert processed_run.status is EvaluationRunStatus.COMPLETED
        assert target_invoker.invocations == 2
        assert len(run_repository.results) == 2
        assert [result.attempt for result in run_repository.results] == [1, 2]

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
        )

        await use_case.execute()

        result = run_repository.results[0]
        assert result.passed is False
        assert result.score == 0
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
        )

        processed_run = await use_case.execute()

        assert target_invoker.invocations == 0
        assert evaluation_run.status is EvaluationRunStatus.FAILED
        assert processed_run is evaluation_run

    async def test_when_active_run_is_cancelled_expect_provider_work_stops_promptly(self) -> None:
        class BlockingTargetInvoker:
            def __init__(self) -> None:
                self.started = asyncio.Event()

            async def invoke(self, *_: object) -> None:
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

            async def invoke(self, *_: object) -> None:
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


class TestGetEvaluationRunUseCase:
    async def test_when_run_exists_expect_persisted_results_returned(self) -> None:
        evaluation = _an_evaluation(repetitions=1)
        evaluation_run = _a_created_evaluation_run(evaluation)
        run_repository = InMemoryEvaluationRunRepository([evaluation_run])
        result = await StubEvaluationEngine().evaluate(
            RUN_ID, evaluation, _an_evaluation_case(), "A helpful answer", 1, asyncio.Event()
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


class TestEvaluationRunResultsAndCancellation:
    async def test_when_run_exists_expect_cancellation(self) -> None:
        evaluation = _an_evaluation(repetitions=1)
        evaluation_run = _a_created_evaluation_run(evaluation)
        run_repository = InMemoryEvaluationRunRepository([evaluation_run])
        result = await StubEvaluationEngine().evaluate(
            RUN_ID, evaluation, _an_evaluation_case(), "A helpful answer", 1, asyncio.Event()
        )
        await run_repository.save_result(result)

        cancelled = await CancelEvaluationRunUseCase(
            run_repository, FixedClock(), InMemoryEvaluationRunCancellationRegistry()
        ).execute(RUN_ID)

        assert cancelled.status is EvaluationRunStatus.CANCELLED
