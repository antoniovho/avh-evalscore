import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

from deepeval.metrics import AnswerRelevancyMetric, GEval, ToxicityMetric
from deepeval.models import LiteLLMModel
from deepeval.test_case import LLMTestCase, SingleTurnParams

from evalscore.application.ports.output.providers.evaluation_engine_port import EvaluationEnginePort
from evalscore.config import ProviderProfilesSettings
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.evaluations.evaluation import (
    DeepEvalMetricKind,
    Evaluation,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TraceStep,
    TraceStepKind,
)
from evalscore.infrastructure.adapters.output.providers.common.configuration import (
    _get_litellm_profile,
)
from evalscore.infrastructure.adapters.output.providers.common.messages import _input_for_case
from evalscore.infrastructure.adapters.output.providers.common.tracing import (
    _response_for_trace,
    _trace_json,
)


class DeepEvalEvaluationEngineAdapter(EvaluationEnginePort):
    """Evaluate output through DeepEval and its configured LLM-as-a-judge model."""

    def __init__(self, profiles: ProviderProfilesSettings) -> None:
        self._profiles = profiles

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
        profile = _get_litellm_profile(self._profiles, evaluation.evaluator.profile)
        model = TracingJudgeLiteLLMModel(
            model=evaluation.evaluator.model,
            api_key=profile.api_key.get_secret_value(),
            base_url=str(profile.api_base) if profile.api_base is not None else None,
            temperature=0,
            trace_profile=evaluation.evaluator.profile,
        )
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


class TracingJudgeLiteLLMModel(LiteLLMModel):
    """Capture DeepEval's parsed judge prompt/response without retaining credentials."""

    def __init__(self, *, trace_profile: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self._trace_profile = trace_profile
        self._trace_steps: list[TraceStep] = []

    @property
    def trace(self) -> EvaluationTrace:
        return EvaluationTrace(steps=tuple(self._trace_steps))

    def generate(self, prompt, schema=None, audio=None):
        started_at = datetime.now(UTC)
        response = super().generate(prompt, schema=schema, audio=audio)
        finished_at = datetime.now(UTC)
        parsed_output = response[0] if isinstance(response, tuple) else response
        self._trace_steps.append(
            TraceStep(
                kind=TraceStepKind.MODEL,
                name=str(self.model),
                input=_trace_json({"model": str(self.model), "prompt": prompt}),
                output=_trace_json(_response_for_trace(parsed_output)),
                started_at=started_at,
                finished_at=finished_at,
                metadata={"role": "judge", "profile": self._trace_profile},
            )
        )
        return response


def _metric_for(evaluation: Evaluation, model: LiteLLMModel):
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
