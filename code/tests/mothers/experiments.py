from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from uuid import UUID, uuid5

from evalscore.application.queries.experiments import ExperimentPage, ListExperimentsQuery
from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationMetricResult,
    EvaluationResult,
    EvaluationResultErrorCode,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation import TargetConfiguration, TargetKind
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.evaluations.metric_catalog import MetricKind
from evalscore.domain.model.evaluations.scorecard import JudgeConfiguration
from evalscore.domain.model.experiments.experiment import (
    ArenaMatch,
    ArenaStatus,
    Experiment,
    ExperimentVariant,
)
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TraceStep,
    TraceStepKind,
)
from tests.mothers.application import InMemoryEvaluationRunRepository
from tests.mothers.evaluations import EVALUATION_ID, NOW, a_scorecard

EXPERIMENT_ID = UUID("00000000-0000-0000-0000-0000000000e1")
CASE_A = UUID("00000000-0000-0000-0000-0000000000ca")
CASE_B = UUID("00000000-0000-0000-0000-0000000000cb")
RUN_IDS = {
    "base": UUID("00000000-0000-0000-0000-0000000000f1"),
    "fast": UUID("00000000-0000-0000-0000-0000000000f2"),
    "smart": UUID("00000000-0000-0000-0000-0000000000f3"),
}


def a_variant(
    name: str = "base", status: EvaluationRunStatus = EvaluationRunStatus.COMPLETED
) -> ExperimentVariant:
    return ExperimentVariant(
        name=name,
        target=TargetConfiguration(kind=TargetKind.HTTP, profile=f"runtime-{name}"),
        run_id=RUN_IDS.get(name, uuid5(EXPERIMENT_ID, name)),
        run_status=status,
    )


def an_experiment(
    *variants: ExperimentVariant,
    baseline: str = "base",
    repetitions: int = 2,
    arena_criteria: str | None = None,
    arena_status: ArenaStatus = ArenaStatus.NOT_REQUESTED,
    arena_matches: tuple[ArenaMatch, ...] = (),
) -> Experiment:
    return Experiment(
        identifier=EXPERIMENT_ID,
        name="Model bake-off",
        description="Compare the support targets.",
        evaluation_id=EVALUATION_ID,
        variants=variants or (a_variant("base"), a_variant("fast")),
        baseline_variant=baseline,
        repetitions=repetitions,
        created_at=NOW,
        updated_at=NOW,
        arena_criteria=arena_criteria,
        arena_status=arena_status,
        arena_matches=arena_matches,
    )


def a_scored_result(
    score: float,
    *,
    case_id: UUID = CASE_A,
    attempt: int = 1,
    run_id: UUID = RUN_IDS["base"],
    threshold: float = 0.5,
    cost_usd: float | None = None,
    latency_ms: int | None = None,
    tools: tuple[str, ...] = (),
) -> EvaluationResult:
    passed = score >= threshold
    return EvaluationResult(
        identifier=uuid5(case_id, f"{run_id}:{score}:{attempt}"),
        run_id=run_id,
        case_id=case_id,
        attempt=attempt,
        output=f"answer {score}",
        score=score,
        passed=passed,
        reasoning="scored",
        metric_scores=(
            EvaluationMetricResult(
                metric_id="accuracy",
                kind=MetricKind.G_EVAL,
                score=score,
                passed=passed,
                reasoning="scored",
            ),
        ),
        created_at=NOW,
        trace=_a_trace(cost_usd, latency_ms, tools),
    )


def a_failed_attempt(
    *, case_id: UUID = CASE_A, attempt: int = 1, run_id: UUID = RUN_IDS["base"]
) -> EvaluationResult:
    return EvaluationResult.errored(
        identifier=uuid5(case_id, f"{run_id}:error:{attempt}"),
        run_id=run_id,
        case_id=case_id,
        attempt=attempt,
        scorecard=a_scorecard(),
        error_code=EvaluationResultErrorCode.TARGET_INVOCATION_ERROR,
        error=TimeoutError("target timed out"),
        created_at=NOW,
    )


def _a_trace(
    cost_usd: float | None, latency_ms: int | None, tools: tuple[str, ...]
) -> EvaluationTrace | None:
    if cost_usd is None and latency_ms is None and not tools:
        return None
    finished = NOW + timedelta(milliseconds=latency_ms or 0)
    model = TraceStep(
        kind=TraceStepKind.MODEL,
        name="model",
        input="question",
        output="answer",
        started_at=NOW,
        finished_at=finished,
        cost_usd=cost_usd,
    )
    calls = tuple(
        TraceStep(
            kind=TraceStepKind.TOOL,
            name=tool,
            input="{}",
            output="{}",
            started_at=NOW,
            finished_at=NOW,
        )
        for tool in tools
    )
    return EvaluationTrace(steps=(model, *calls))


class InMemoryExperimentRepository:
    """Stores experiments and reads variant run statuses live from the run repository."""

    def __init__(self, runs: InMemoryEvaluationRunRepository | None = None) -> None:
        self.runs = runs or InMemoryEvaluationRunRepository()
        self.experiments: dict[UUID, Experiment] = {}

    async def create(self, experiment: Experiment, runs: Sequence[EvaluationRun]) -> Experiment:
        for run in runs:
            await self.runs.save(run)
        self.experiments[experiment.identifier] = experiment
        return self._live(experiment)

    async def save(
        self, experiment: Experiment, *, claimed_at: datetime | None = None
    ) -> Experiment:
        stored = self.experiments.get(experiment.identifier)
        if (
            claimed_at is not None
            and stored is not None
            and (stored.arena_status is not ArenaStatus.RUNNING or stored.updated_at != claimed_at)
        ):
            return self._live(stored)
        self.experiments[experiment.identifier] = experiment
        return self._live(experiment)

    async def find_by_id(self, identifier: UUID) -> Experiment | None:
        experiment = self.experiments.get(identifier)
        return self._live(experiment) if experiment is not None else None

    async def find_page(self, query: ListExperimentsQuery) -> ExperimentPage:
        matching = sorted(
            (
                self._live(experiment)
                for experiment in self.experiments.values()
                if query.evaluation_id in (None, experiment.evaluation_id)
            ),
            key=lambda experiment: (experiment.created_at, experiment.name),
            reverse=query.order is SortOrder.DESC,
        )
        return ExperimentPage(
            data=tuple(matching[query.offset : query.offset + query.limit]),
            offset=query.offset,
            limit=query.limit,
            total=len(matching),
        )

    async def claim_next_pending_arena(self, started_at: datetime) -> Experiment | None:
        for identifier, stored in self.experiments.items():
            experiment = self._live(stored)
            if experiment.arena_status is ArenaStatus.PENDING and experiment.runs_finished:
                experiment.start_arena(started_at)
                self.experiments[identifier] = experiment
                return replace(experiment)
        return None

    def _live(self, experiment: Experiment) -> Experiment:
        return replace(
            experiment,
            variants=tuple(
                replace(variant, run_status=self.runs.runs[variant.run_id].status)
                if variant.run_id in self.runs.runs
                else variant
                for variant in experiment.variants
            ),
        )


class StubArenaJudge:
    """Prefers the longest output, or fails with ``error`` when configured."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[JudgeConfiguration, str, UUID, dict[str, str]]] = []

    async def compare(
        self,
        judge: JudgeConfiguration,
        criteria: str,
        evaluation_case: EvaluationCase,
        outputs: Mapping[str, str],
    ) -> str:
        self.calls.append((judge, criteria, evaluation_case.identifier, dict(outputs)))
        if self.error is not None:
            raise self.error
        return max(outputs, key=lambda name: (len(outputs[name]), name))
