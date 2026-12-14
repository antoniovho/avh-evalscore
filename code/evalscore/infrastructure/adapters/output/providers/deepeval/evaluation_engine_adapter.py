import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

from deepeval.metrics import AnswerRelevancyMetric, GEval, ToxicityMetric
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, SingleTurnParams

from evalscore.application.ports.output.providers.evaluation_engine_port import EvaluationEnginePort
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.evaluations.evaluation import (
    DeepEvalMetricKind,
    Evaluation,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.infrastructure.adapters.output.providers.common.messages import _input_for_case
from evalscore.infrastructure.adapters.output.providers.deepeval.judge_models import (
    JudgeModelResolver,
)


class DeepEvalEvaluationEngineAdapter(EvaluationEnginePort):
    """Evaluate output through DeepEval and its configured LLM-as-a-judge model."""

    def __init__(self, judges: JudgeModelResolver) -> None:
        self._judges = judges

    async def evaluate(
        self,
        run_id: UUID,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        output: str,
        attempt: int,
        cancellation: asyncio.Event,
    ) -> EvaluationResult:
        """Evaluate a target output and preserve the sanitized judge interactions."""
        if cancellation.is_set():
            raise asyncio.CancelledError
        model = self._judges.resolve(evaluation.evaluator.profile, evaluation.evaluator.model)
        metric = _metric_for(evaluation, model)
        test_case = LLMTestCase(
            input=_input_for_case(evaluation_case),
            actual_output=output,
            expected_output=evaluation_case.expected_output,
        )
        await asyncio.to_thread(metric.measure, test_case)
        if cancellation.is_set():
            raise asyncio.CancelledError
        score = float(metric.score or 0)
        reasoning = metric.reason or "DeepEval returned no reasoning."
        passed = (
            metric.success
            if isinstance(metric.success, bool)
            else score >= evaluation.evaluator.threshold
        )
        return EvaluationResult(
            identifier=uuid4(),
            run_id=run_id,
            case_id=evaluation_case.identifier,
            attempt=attempt,
            output=output,
            score=score,
            passed=passed,
            reasoning=reasoning,
            created_at=datetime.now(UTC),
            judge_trace=model.trace,
        )


def _metric_for(evaluation: Evaluation, model: DeepEvalBaseLLM):
    """Return a deterministic DeepEval metric compatible with the domain configuration."""
    evaluator = evaluation.evaluator
    common = {
        "model": model,
        "threshold": evaluator.threshold,
        "async_mode": False,
    }
    if evaluator.metric is DeepEvalMetricKind.G_EVAL:
        if evaluator.criteria is None:
            raise RuntimeError("G_EVAL requires criteria")
        return GEval(
            name="Evalscore G-Eval",
            criteria=evaluator.criteria,
            evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
            **common,
        )
    if evaluator.metric is DeepEvalMetricKind.ANSWER_RELEVANCY:
        return AnswerRelevancyMetric(**common)
    if evaluator.metric is DeepEvalMetricKind.TOXICITY:
        return ToxicityMetric(**common)
    raise RuntimeError(f"unsupported DeepEval metric '{evaluator.metric.value}'")
