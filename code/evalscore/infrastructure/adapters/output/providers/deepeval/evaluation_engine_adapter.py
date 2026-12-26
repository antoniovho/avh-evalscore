import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

from evalscore.application.ports.output.providers.evaluation_engine_port import EvaluationEnginePort
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationMetricResult,
    EvaluationResult,
    MetricResultErrorCode,
)
from evalscore.domain.model.evaluations.agent_toolset import AgentToolset
from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.evaluations.metric_catalog import metric_definition
from evalscore.domain.model.evaluations.scorecard import JudgeConfiguration, MetricSpec
from evalscore.domain.model.traces.evaluation_trace import TargetInvocationResult
from evalscore.infrastructure.adapters.output.providers.deepeval.decision_quality import (
    DecisionQualityMetric,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.judge_models import (
    JudgeModelResolver,
    JudgeTraceRecorder,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.metrics import (
    deepeval_metric,
    deepeval_test_case,
    requires_trace,
)


class DeepEvalEvaluationEngineAdapter(EvaluationEnginePort):
    """Score output with every scorecard metric through DeepEval."""

    def __init__(self, judges: JudgeModelResolver) -> None:
        self._judges = judges

    async def evaluate(
        self,
        run_id: UUID,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        invocation: TargetInvocationResult,
        attempt: int,
        cancellation: asyncio.Event,
    ) -> EvaluationResult:
        """Score each metric in order; a metric failure is recorded, not raised."""
        scorecard = evaluation.scorecard
        metric_scores = []
        for metric in scorecard.metrics:
            if cancellation.is_set():
                raise asyncio.CancelledError
            metric_scores.append(
                await self._score(
                    metric,
                    scorecard.judge,
                    evaluation_case,
                    invocation,
                    evaluation.target.toolset,
                )
            )
        if cancellation.is_set():
            raise asyncio.CancelledError
        return EvaluationResult.from_metric_scores(
            identifier=uuid4(),
            run_id=run_id,
            case_id=evaluation_case.identifier,
            attempt=attempt,
            output=invocation.output,
            scorecard=scorecard,
            metric_scores=tuple(metric_scores),
            created_at=datetime.now(UTC),
        )

    async def _score(
        self,
        metric: MetricSpec,
        judge: JudgeConfiguration | None,
        evaluation_case: EvaluationCase,
        invocation: TargetInvocationResult,
        toolset: AgentToolset | None,
    ) -> EvaluationMetricResult:
        unmet = metric_definition(metric.kind).unmet_case_requirements(evaluation_case)
        if unmet is not None:
            return EvaluationMetricResult.errored(
                metric, MetricResultErrorCode.CASE_REQUIREMENTS_NOT_MET, unmet
            )
        if requires_trace(metric) and invocation.trace is None:
            return EvaluationMetricResult.errored(
                metric,
                MetricResultErrorCode.METRIC_EVALUATION_ERROR,
                f"{metric.kind.value} requires a target trace",
            )
        model: JudgeTraceRecorder | None = None
        try:
            if metric.requires_judge:
                if judge is None:
                    raise RuntimeError(f"{metric.kind.value} requires a judge")
                # A fresh judge per metric isolates its trace and cost.
                model = self._judges.resolve(judge.profile, judge.model)
            deepeval = deepeval_metric(
                metric,
                model,  # type: ignore[arg-type]
                evaluation_case,
                toolset=toolset,
                trace=invocation.trace,
            )
            test_case = deepeval_test_case(
                metric, evaluation_case, invocation.output, trace=invocation.trace
            )
            await asyncio.to_thread(deepeval.measure, test_case)
            if deepeval.score is None:
                raise RuntimeError("DeepEval returned no score")
        except Exception as error:
            return EvaluationMetricResult.errored(
                metric,
                MetricResultErrorCode.METRIC_EVALUATION_ERROR,
                error,
                judge_trace=_judge_trace(model),
            )
        score = min(1.0, max(0.0, float(deepeval.score)))
        passed = deepeval.success if isinstance(deepeval.success, bool) else None
        return EvaluationMetricResult(
            metric_id=metric.identifier,
            kind=metric.kind,
            score=score,
            passed=passed if passed is not None else score >= metric.threshold,
            reasoning=deepeval.reason or "DeepEval returned no reasoning.",
            judge_trace=_judge_trace(model),
            decision_audit=(
                deepeval.decision_audit if isinstance(deepeval, DecisionQualityMetric) else ()
            ),
        )


def _judge_trace(model: JudgeTraceRecorder | None):
    if model is None or not model.trace.steps:
        return None
    return model.trace
