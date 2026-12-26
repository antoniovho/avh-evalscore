import asyncio
from datetime import UTC, datetime
from uuid import UUID

from evalscore.application.commands.evaluations import (
    CreateEvaluationCaseCommand,
    CreateEvaluationCommand,
)
from evalscore.application.ports.output.providers.target_invoker_port import TargetInvokerPort
from evalscore.application.queries.evaluation_runs import (
    EvaluationResultPage,
    EvaluationRunPage,
    ListEvaluationCaseRunsQuery,
    ListEvaluationRunResultsQuery,
    ListEvaluationRunsQuery,
)
from evalscore.application.queries.evaluations import (
    EvaluationCasePage,
    EvaluationPage,
    ListEvaluationCasesQuery,
    ListEvaluationsQuery,
)
from evalscore.application.services.availability import (
    AvailabilityStatus,
    EvaluationAvailability,
    ModelAvailability,
)
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationMetricResult,
    EvaluationResult,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
    EvaluationCaseKind,
)
from evalscore.domain.model.prompts.prompt_reference import PromptSnapshot
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TargetInvocationResult,
    TraceStep,
    TraceStepKind,
)
from tests.mothers.evaluations import a_scorecard

FIXED_TIME = datetime(2026, 10, 30, 12, 0, tzinfo=UTC)


EVALUATION_ID = UUID("00000000-0000-0000-0000-000000000001")


CASE_ID = UUID("00000000-0000-0000-0000-000000000002")


RUN_ID = UUID("00000000-0000-0000-0000-000000000003")


RESULT_ID = UUID("00000000-0000-0000-0000-000000000004")


class FixedClock:
    def now(self) -> datetime:
        return FIXED_TIME


class SequenceIdentifiers:
    def __init__(self, identifiers: list[UUID]) -> None:
        self._identifiers = iter(identifiers)

    def new(self) -> UUID:
        return next(self._identifiers)


class CountingIdentifiers:
    def __init__(self) -> None:
        self._next = 1000

    def new(self) -> UUID:
        self._next += 1
        return UUID(int=self._next)


class InMemoryEvaluationRepository:
    def __init__(self) -> None:
        self.evaluations: dict[UUID, Evaluation] = {}
        self.cases: dict[UUID, list[EvaluationCase]] = {}

    async def save(self, evaluation: Evaluation) -> Evaluation:
        self.evaluations[evaluation.identifier] = evaluation
        return evaluation

    async def find_by_id(self, identifier: UUID) -> Evaluation | None:
        return self.evaluations.get(identifier)

    async def find_page(self, query: ListEvaluationsQuery) -> EvaluationPage:
        raise NotImplementedError("Use a repository mock for paginated-query tests.")

    async def find_cases_page(self, query: ListEvaluationCasesQuery) -> EvaluationCasePage:
        raise NotImplementedError("Use a repository mock for paginated-query tests.")

    async def save_case(self, evaluation_case: EvaluationCase) -> EvaluationCase:
        cases = self.cases.setdefault(evaluation_case.evaluation_id, [])
        for index, existing_case in enumerate(cases):
            if existing_case.identifier == evaluation_case.identifier:
                cases[index] = evaluation_case
                return evaluation_case
        cases.append(evaluation_case)
        return evaluation_case

    async def save_cases(self, evaluation_cases: list[EvaluationCase]) -> list[EvaluationCase]:
        for evaluation_case in evaluation_cases:
            await self.save_case(evaluation_case)
        return evaluation_cases

    async def list_cases(self, evaluation_id: UUID) -> list[EvaluationCase]:
        return self.cases.get(evaluation_id, [])

    async def find_case_by_id(self, evaluation_id: UUID, case_id: UUID) -> EvaluationCase | None:
        return next(
            (
                evaluation_case
                for evaluation_case in self.cases.get(evaluation_id, [])
                if evaluation_case.identifier == case_id
            ),
            None,
        )


class InMemoryEvaluationRunRepository:
    def __init__(self, runs: list[EvaluationRun] | None = None) -> None:
        self.runs = {evaluation_run.identifier: evaluation_run for evaluation_run in runs or []}
        self.results: list[EvaluationResult] = []

    async def save(self, evaluation_run: EvaluationRun) -> EvaluationRun:
        self.runs[evaluation_run.identifier] = evaluation_run
        return evaluation_run

    async def claim_next_created(self, started_at: datetime) -> EvaluationRun | None:
        return next(
            (
                evaluation_run
                for evaluation_run in self.runs.values()
                if evaluation_run.status is EvaluationRunStatus.CREATED
            ),
            None,
        )

    async def transition(
        self,
        evaluation_run: EvaluationRun,
        expected_statuses: tuple[EvaluationRunStatus, ...],
    ) -> EvaluationRun | None:
        current = self.runs.get(evaluation_run.identifier)
        if current is None or current.status not in expected_statuses:
            return current
        self.runs[evaluation_run.identifier] = evaluation_run
        return evaluation_run

    async def find_by_id(self, identifier: UUID) -> EvaluationRun | None:
        return self.runs.get(identifier)

    async def save_result(self, result: EvaluationResult) -> EvaluationResult:
        self.results.append(result)
        return result

    async def list_results(self, run_id: UUID) -> list[EvaluationResult]:
        return [result for result in self.results if result.run_id == run_id]

    async def find_result(self, run_id: UUID, result_id: UUID) -> EvaluationResult | None:
        return next(
            (
                result
                for result in self.results
                if result.run_id == run_id and result.identifier == result_id
            ),
            None,
        )

    async def find_page(
        self, query: ListEvaluationRunsQuery | ListEvaluationCaseRunsQuery
    ) -> EvaluationRunPage:
        raise NotImplementedError("Use a repository mock for paginated-query tests.")

    async def find_results_page(self, query: ListEvaluationRunResultsQuery) -> EvaluationResultPage:
        raise NotImplementedError("Use a repository mock for paginated-query tests.")


class StubTargetInvoker:
    def __init__(self) -> None:
        self.invocations = 0
        self.prompts: list[PromptSnapshot | None] = []

    async def invoke(
        self,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        cancellation: asyncio.Event,
        *,
        prompt: PromptSnapshot | None = None,
    ) -> TargetInvocationResult:
        self.invocations += 1
        self.prompts.append(prompt)
        return TargetInvocationResult(output="The request was completed successfully.")


class TraceTargetInvoker(StubTargetInvoker):
    async def invoke(
        self,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        cancellation: asyncio.Event,
        *,
        prompt: PromptSnapshot | None = None,
    ) -> TargetInvocationResult:
        self.invocations += 1
        return TargetInvocationResult(
            output="The request was completed successfully.",
            trace=EvaluationTrace(
                steps=(
                    TraceStep(
                        kind=TraceStepKind.TOOL,
                        name="get_order",
                        input=None,
                        output=None,
                        started_at=FIXED_TIME,
                        finished_at=FIXED_TIME,
                    ),
                    TraceStep(
                        kind=TraceStepKind.AGENT,
                        name="billing-specialist",
                        input=None,
                        output=None,
                        started_at=FIXED_TIME,
                        finished_at=FIXED_TIME,
                    ),
                )
            ),
        )


class StubEvaluationEngine:
    async def evaluate(
        self,
        run_id: UUID,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        invocation: TargetInvocationResult,
        attempt: int,
        cancellation: asyncio.Event,
    ) -> EvaluationResult:
        return EvaluationResult(
            identifier=RESULT_ID,
            run_id=run_id,
            case_id=evaluation_case.identifier,
            attempt=attempt,
            output=invocation.output,
            score=1.0,
            passed=True,
            reasoning="The output meets the configured criteria.",
            metric_scores=tuple(
                EvaluationMetricResult(
                    metric_id=metric.identifier,
                    kind=metric.kind,
                    score=1.0,
                    passed=True,
                    reasoning="The output meets the configured criteria.",
                )
                for metric in evaluation.scorecard.metrics
            ),
            created_at=FIXED_TIME,
        )


class StaticTargetInvokerResolver:
    def __init__(self, target_invoker: TargetInvokerPort) -> None:
        self._target_invoker = target_invoker

    def resolve(self, evaluation: Evaluation) -> TargetInvokerPort:
        return self._target_invoker


class InMemoryEvaluationRunCancellationRegistry:
    def __init__(self) -> None:
        self.events: dict[UUID, asyncio.Event] = {}

    def register(self, run_id: UUID) -> asyncio.Event:
        event = asyncio.Event()
        self.events[run_id] = event
        return event

    def unregister(self, run_id: UUID) -> None:
        self.events.pop(run_id, None)

    def request_cancellation(self, run_id: UUID) -> None:
        event = self.events.get(run_id)
        if event is not None:
            event.set()


class AvailableEvaluationChecker:
    async def check(self, evaluation: Evaluation) -> EvaluationAvailability:
        checks = [
            ModelAvailability(
                role="judge",
                profile=evaluation.scorecard.judge.profile,
                model=evaluation.scorecard.judge.model,
                status=AvailabilityStatus.AVAILABLE,
            )
        ]
        if evaluation.target.kind is TargetKind.LITELLM:
            checks.append(
                ModelAvailability(
                    role="target",
                    profile=evaluation.target.profile,
                    model=evaluation.target.model or "",
                    status=AvailabilityStatus.AVAILABLE,
                )
            )
        return EvaluationAvailability(checks=tuple(checks))


class UnavailableEvaluationChecker:
    async def check(self, evaluation: Evaluation) -> EvaluationAvailability:
        return EvaluationAvailability(
            checks=(
                ModelAvailability(
                    role="judge",
                    profile=evaluation.scorecard.judge.profile,
                    model=evaluation.scorecard.judge.model,
                    status=AvailabilityStatus.UNAVAILABLE,
                    detail="the model is not available to this gateway profile",
                ),
            )
        )


def _a_create_evaluation_command() -> CreateEvaluationCommand:
    return CreateEvaluationCommand(
        name="Customer support response quality",
        description="Validates helpful customer-support responses.",
        target=TargetConfiguration(
            kind=TargetKind.LITELLM,
            profile="openai",
            model="openai/gpt-4.1-mini",
        ),
        scorecard=a_scorecard(),
    )


def _a_create_evaluation_case_command() -> CreateEvaluationCaseCommand:
    return CreateEvaluationCaseCommand(
        evaluation_id=EVALUATION_ID,
        kind=EvaluationCaseKind.SINGLE_TURN,
        input="How can I change my shipping address?",
        messages=(),
        expected_output="Explain the address change process.",
    )


def _an_evaluation(repetitions: int) -> Evaluation:
    command = _a_create_evaluation_command()
    return Evaluation(
        identifier=EVALUATION_ID,
        name=command.name,
        description=command.description,
        target=command.target,
        scorecard=command.scorecard,
        repetitions=repetitions,
        concurrency=1,
        created_at=FIXED_TIME,
        updated_at=FIXED_TIME,
    )


def _an_evaluation_case() -> EvaluationCase:
    command = _a_create_evaluation_case_command()
    return EvaluationCase(
        identifier=CASE_ID,
        evaluation_id=command.evaluation_id,
        kind=command.kind,
        input=command.input,
        messages=command.messages,
        expected_output=command.expected_output,
        created_at=FIXED_TIME,
        updated_at=FIXED_TIME,
    )


def _a_created_evaluation_run(evaluation: Evaluation) -> EvaluationRun:
    return EvaluationRun(
        identifier=RUN_ID,
        evaluation_id=evaluation.identifier,
        snapshot=evaluation,
        status=EvaluationRunStatus.CREATED,
        created_at=FIXED_TIME,
    )
