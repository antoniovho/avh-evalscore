from deepeval.metrics import AnswerRelevancyMetric, GEval, ToxicityMetric
from deepeval.models import LiteLLMModel

from evalscore.domain.model.evaluations.evaluation import (
    DeepEvalMetricKind,
)
from evalscore.domain.model.traces.evaluation_trace import TraceStepKind
from evalscore.infrastructure.adapters.output.providers.deepeval.evaluation_engine_adapter import (
    TracingJudgeLiteLLMModel,
    _metric_for,
)
from tests.mothers.providers import _evaluation


class TestDeepEvalMetrics:
    def test_when_metric_is_supported_expect_matching_deepeval_metric(self) -> None:
        model = LiteLLMModel(model="openai/gpt-4.1-mini", api_key="test-key")

        assert isinstance(_metric_for(_evaluation(DeepEvalMetricKind.G_EVAL), model), GEval)
        assert isinstance(
            _metric_for(_evaluation(DeepEvalMetricKind.ANSWER_RELEVANCY), model),
            AnswerRelevancyMetric,
        )
        assert isinstance(
            _metric_for(_evaluation(DeepEvalMetricKind.TOXICITY), model),
            ToxicityMetric,
        )


class TestTracingJudgeLiteLLMModel:
    def test_when_deepeval_generates_expect_sanitized_judge_step(self, monkeypatch) -> None:
        monkeypatch.setattr(
            LiteLLMModel,
            "generate",
            lambda *_args, **_kwargs: ('{"score": 1}', None),
        )
        model = TracingJudgeLiteLLMModel(
            model="openai/gpt-4.1-mini",
            api_key="test-key",
            trace_profile="judge",
        )

        model.generate("Judge whether the answer is correct.")

        step = model.trace.steps[0]
        assert step.kind is TraceStepKind.MODEL
        assert step.metadata == {"role": "judge", "profile": "judge"}
        assert "Judge whether" in (step.input or "")
        assert "score" in (step.output or "")
