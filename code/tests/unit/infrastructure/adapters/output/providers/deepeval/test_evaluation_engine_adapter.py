import asyncio
from types import SimpleNamespace
from uuid import UUID

import pytest
from deepeval.metrics import AnswerRelevancyMetric, GEval, ToxicityMetric
from deepeval.models import LiteLLMModel

from evalscore.domain.model.evaluations.evaluation import DeepEvalMetricKind
from evalscore.infrastructure.adapters.output.providers.deepeval import (
    evaluation_engine_adapter,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.evaluation_engine_adapter import (
    DeepEvalEvaluationEngineAdapter,
    _metric_for,
)
from tests.mothers.evaluations import a_trace, a_trajectory_case
from tests.mothers.providers import _evaluation

RUN_ID = UUID("00000000-0000-0000-0000-000000000010")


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


class TestDeepEvalEvaluationEngineAdapter:
    @pytest.fixture
    def judges(self, mocker):
        judges = mocker.Mock()
        judges.resolve.return_value = SimpleNamespace(trace=a_trace())
        return judges

    async def test_when_case_is_evaluated_expect_judge_of_profile_and_its_trace(
        self, judges, monkeypatch
    ) -> None:
        metric = SimpleNamespace(
            score=0.9, reason="Accurate.", success=True, measure=lambda _: None
        )
        monkeypatch.setattr(evaluation_engine_adapter, "_metric_for", lambda *_: metric)
        evaluation = _evaluation(DeepEvalMetricKind.ANSWER_RELEVANCY)

        result = await DeepEvalEvaluationEngineAdapter(judges).evaluate(
            RUN_ID, evaluation, a_trajectory_case(), "Order dispatched.", 1, asyncio.Event()
        )

        judges.resolve.assert_called_once_with("judge", "openai/gpt-4.1-mini")
        assert (result.score, result.passed, result.reasoning) == (0.9, True, "Accurate.")
        assert result.judge_trace == a_trace()

    async def test_when_run_is_already_cancelled_expect_no_judge_resolution(self, judges) -> None:
        cancellation = asyncio.Event()
        cancellation.set()

        with pytest.raises(asyncio.CancelledError):
            await DeepEvalEvaluationEngineAdapter(judges).evaluate(
                RUN_ID,
                _evaluation(DeepEvalMetricKind.TOXICITY),
                a_trajectory_case(),
                "Order dispatched.",
                1,
                cancellation,
            )

        judges.resolve.assert_not_called()
