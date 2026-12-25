import asyncio
from dataclasses import replace
from types import SimpleNamespace
from uuid import UUID

import pytest

from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResultErrorCode,
    EvaluationResultStatus,
    MetricResultErrorCode,
)
from evalscore.domain.model.evaluations.metric_catalog import MetricKind
from evalscore.domain.model.evaluations.scorecard import MetricSpec
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace, TargetInvocationResult
from evalscore.infrastructure.adapters.output.providers.deepeval import (
    evaluation_engine_adapter,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.decision_quality import (
    DecisionQualityMetric,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.evaluation_engine_adapter import (
    DeepEvalEvaluationEngineAdapter,
)
from tests.mothers.evaluations import (
    a_decision_audit_entry,
    a_deterministic_metric,
    a_judged_metric,
    a_scorecard,
    a_trace,
    a_trajectory_case,
    an_agent_trace,
)
from tests.mothers.providers import _evaluation

RUN_ID = UUID("00000000-0000-0000-0000-000000000010")


class _FakeMetric:
    def __init__(self, score: float | None, success: bool | None = True, error=None) -> None:
        self.score = score
        self.success = success
        self.reason = "Accurate."
        self._error = error

    def measure(self, _test_case) -> None:
        if self._error is not None:
            raise self._error


class _AuditedMetric(DecisionQualityMetric):
    def __init__(self) -> None:
        self.score = 0.3
        self.success = False
        self.reason = "1 decisions audited: 1 SUBOPTIMAL"
        self.decision_audit = (a_decision_audit_entry(),)

    def measure(self, _test_case, *_args, **_kwargs) -> float:
        return 0.3


class TestDeepEvalEvaluationEngineAdapter:
    @pytest.fixture
    def judges(self, mocker):
        judges = mocker.Mock()
        judges.resolve.side_effect = lambda *_: SimpleNamespace(trace=a_trace())
        return judges

    async def test_when_metrics_are_scored_expect_fresh_judge_per_judged_metric(
        self, judges, monkeypatch
    ) -> None:
        monkeypatch.setattr(
            evaluation_engine_adapter, "deepeval_metric", lambda *_, **__: _FakeMetric(0.9)
        )
        scorecard = a_scorecard(
            a_judged_metric("accuracy"), a_judged_metric("tone"), a_deterministic_metric()
        )

        result = await _evaluate(judges, scorecard)

        assert judges.resolve.call_count == 2
        judges.resolve.assert_called_with("judge", "openai/gpt-4.1-mini")
        assert [metric.judge_trace for metric in result.metric_scores] == [
            a_trace(),
            a_trace(),
            None,
        ]
        assert (result.score, result.passed) == (pytest.approx(0.9), True)

    async def test_when_case_lacks_required_field_expect_metric_errored_without_judge(
        self, judges
    ) -> None:
        faithfulness = MetricSpec(
            identifier="faithful", kind=MetricKind.FAITHFULNESS, threshold=0.5, weight=1
        )

        result = await _evaluate(judges, a_scorecard(faithfulness))

        metric = result.metric_scores[0]
        assert metric.error_code is MetricResultErrorCode.CASE_REQUIREMENTS_NOT_MET
        assert metric.error_message == "FAITHFULNESS requires case fields: retrievalContext"
        assert result.error_code is EvaluationResultErrorCode.EVALUATION_ENGINE_ERROR
        judges.resolve.assert_not_called()

    @pytest.mark.parametrize(
        ("fake", "message"),
        [
            (_FakeMetric(None), "RuntimeError: DeepEval returned no score"),
            (_FakeMetric(0.5, error=ValueError("judge broke")), "ValueError: judge broke"),
        ],
        ids=["no-score", "raises"],
    )
    async def test_when_metric_fails_expect_metric_error_with_judge_trace_kept(
        self, judges, monkeypatch, fake: _FakeMetric, message: str
    ) -> None:
        real = evaluation_engine_adapter.deepeval_metric
        monkeypatch.setattr(
            evaluation_engine_adapter,
            "deepeval_metric",
            lambda spec, *args, **kwargs: (
                fake if spec.requires_judge else real(spec, *args, **kwargs)
            ),
        )
        scorecard = a_scorecard(a_judged_metric(), a_deterministic_metric())

        result = await _evaluate(judges, scorecard)

        errored, scored = result.metric_scores
        assert errored.error_code is MetricResultErrorCode.METRIC_EVALUATION_ERROR
        assert errored.error_message == message
        assert errored.judge_trace == a_trace()
        assert scored.error_code is None
        assert result.status is EvaluationResultStatus.ERROR

    async def test_when_deepeval_reports_no_success_expect_threshold_verdict_and_clamped_score(
        self, judges, monkeypatch
    ) -> None:
        monkeypatch.setattr(
            evaluation_engine_adapter, "deepeval_metric", lambda *_, **__: _FakeMetric(1.2, None)
        )

        result = await _evaluate(judges, a_scorecard(a_deterministic_metric()))

        assert (result.metric_scores[0].score, result.metric_scores[0].passed) == (1.0, True)

    async def test_when_deterministic_metric_scores_real_output_expect_exact_match_verdict(
        self, judges
    ) -> None:
        scorecard = a_scorecard(replace(a_deterministic_metric(), threshold=1.0))

        result = await _evaluate(judges, scorecard, output="Order ORD-123 is dispatched.")

        assert (result.score, result.passed) == (1.0, True)
        judges.resolve.assert_not_called()

    async def test_when_agent_metric_has_no_target_trace_expect_metric_errored(
        self, judges
    ) -> None:
        metric = MetricSpec(
            identifier="loops", kind=MetricKind.AGENT_LOOP_DETECTION, threshold=0.5, weight=1
        )

        result = await _evaluate(judges, a_scorecard(metric))

        errored = result.metric_scores[0]
        assert errored.error_code is MetricResultErrorCode.METRIC_EVALUATION_ERROR
        assert errored.error_message == "AGENT_LOOP_DETECTION requires a target trace"

    @pytest.mark.parametrize(
        ("params", "expected"),
        [
            ({"allowedTools": ["get_order"]}, (1.0, True)),
            ({"deniedTools": ["get_order"]}, (0.0, False)),
        ],
        ids=["allowed", "denied"],
    )
    async def test_when_tool_permission_scores_agent_trace_expect_verdict_without_judge(
        self, judges, params: dict[str, object], expected: tuple[float, bool]
    ) -> None:
        metric = MetricSpec(
            identifier="perm", kind=MetricKind.TOOL_PERMISSION, threshold=1, weight=1, params=params
        )

        result = await _evaluate(judges, a_scorecard(metric), trace=an_agent_trace())

        assert (result.metric_scores[0].score, result.metric_scores[0].passed) == expected
        judges.resolve.assert_not_called()

    async def test_when_decision_quality_scores_trace_expect_audit_on_metric_result(
        self, judges, monkeypatch
    ) -> None:
        monkeypatch.setattr(
            evaluation_engine_adapter, "deepeval_metric", lambda *_, **__: _AuditedMetric()
        )
        metric = MetricSpec(
            identifier="decisions", kind=MetricKind.DECISION_QUALITY, threshold=0.5, weight=1
        )

        result = await _evaluate(judges, a_scorecard(metric), trace=an_agent_trace())

        assert result.metric_scores[0].decision_audit == (a_decision_audit_entry(),)

    async def test_when_run_is_already_cancelled_expect_no_judge_resolution(self, judges) -> None:
        cancellation = asyncio.Event()
        cancellation.set()

        with pytest.raises(asyncio.CancelledError):
            await _evaluate(judges, a_scorecard(), cancellation=cancellation)

        judges.resolve.assert_not_called()


async def _evaluate(
    judges,
    scorecard,
    output="Order dispatched.",
    cancellation=None,
    trace: EvaluationTrace | None = None,
):
    return await DeepEvalEvaluationEngineAdapter(judges).evaluate(
        RUN_ID,
        _evaluation(scorecard),
        a_trajectory_case(),
        TargetInvocationResult(output=output, trace=trace),
        1,
        cancellation or asyncio.Event(),
    )
