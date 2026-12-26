from datetime import timedelta
from uuid import UUID, uuid5

from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationMetricResult,
    EvaluationResult,
    EvaluationResultErrorCode,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation import TargetConfiguration, TargetKind
from evalscore.domain.model.evaluations.metric_catalog import MetricKind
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
    threshold: float = 0.5,
    cost_usd: float | None = None,
    latency_ms: int | None = None,
    tools: tuple[str, ...] = (),
) -> EvaluationResult:
    passed = score >= threshold
    return EvaluationResult(
        identifier=uuid5(case_id, f"{score}:{attempt}"),
        run_id=RUN_IDS["base"],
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


def a_failed_attempt(*, case_id: UUID = CASE_A, attempt: int = 1) -> EvaluationResult:
    return EvaluationResult.errored(
        identifier=uuid5(case_id, f"error:{attempt}"),
        run_id=RUN_IDS["base"],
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
