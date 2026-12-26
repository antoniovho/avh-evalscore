from datetime import UTC, datetime, timedelta

import pytest

from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TokenUsage,
    ToolCall,
    TraceStep,
    TraceStepKind,
)
from evalscore.domain.model.traces.trace_efficiency import EfficiencyReport

START = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


def a_tool_step(
    name: str, arguments: str | None = '{"orderId":"A-1"}', second: int = 0
) -> TraceStep:
    return TraceStep(
        kind=TraceStepKind.TOOL,
        name=name,
        input=arguments,
        output="ok",
        started_at=START + timedelta(seconds=second),
        finished_at=START + timedelta(seconds=second),
    )


def a_model_step(
    second: int = 0,
    *,
    ttft_ms: int | None = None,
    tool_calls: tuple[ToolCall, ...] = (),
    cost_usd: float | None = 0.01,
) -> TraceStep:
    return TraceStep(
        kind=TraceStepKind.MODEL,
        input="prompt",
        output="answer",
        started_at=START + timedelta(seconds=second),
        finished_at=START + timedelta(seconds=second, milliseconds=500),
        usage=TokenUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15),
        cost_usd=cost_usd,
        ttft_ms=ttft_ms,
        tool_calls=tool_calls,
    )


def tool_sequence(*names: str) -> EvaluationTrace:
    return EvaluationTrace(steps=tuple(a_tool_step(name) for name in names))


class TestEfficiencyReport:
    def test_when_agent_trace_is_measured_expect_calls_tokens_cost_and_latency(self) -> None:
        trace = EvaluationTrace(
            steps=(
                a_model_step(0, ttft_ms=120),
                a_tool_step("get_order", second=1),
                a_model_step(2, ttft_ms=80),
            )
        )

        report = EfficiencyReport.from_trace(trace)

        assert report == EfficiencyReport(
            model_calls=2,
            tool_calls=1,
            redundant_tool_calls=0,
            loops_detected=0,
            total_tokens=30,
            cost_usd=pytest.approx(0.02),
            latency_ms=2500,
            ttft_ms=120,
        )

    def test_when_trace_is_empty_expect_zero_work_and_unknown_cost(self) -> None:
        report = EfficiencyReport.from_trace(EvaluationTrace(steps=()))

        assert report == EfficiencyReport(
            model_calls=0,
            tool_calls=0,
            redundant_tool_calls=0,
            loops_detected=0,
            total_tokens=0,
            cost_usd=None,
            latency_ms=0,
            ttft_ms=None,
        )

    def test_when_calls_repeat_arguments_in_another_key_order_expect_redundant(self) -> None:
        trace = EvaluationTrace(
            steps=(
                a_tool_step("search", '{"q":"a","page":1}'),
                a_tool_step("search", '{"page": 1, "q": "a"}'),
                a_tool_step("search", '{"q":"b","page":1}'),
                a_tool_step("search", "not json"),
                a_tool_step("search", "not json"),
            )
        )

        assert EfficiencyReport.from_trace(trace).redundant_tool_calls == 2

    def test_when_trace_has_no_tool_steps_expect_model_requested_calls(self) -> None:
        call = ToolCall(name="get_order", arguments='{"orderId":"A-1"}')
        trace = EvaluationTrace(steps=(a_model_step(tool_calls=(call, call)),))

        report = EfficiencyReport.from_trace(trace)

        assert (report.tool_calls, report.redundant_tool_calls) == (2, 1)

    @pytest.mark.parametrize(
        ("names", "loops"),
        [
            (("a", "b", "c"), 0),
            (("a", "a"), 1),
            (("a", "a", "a", "a"), 1),
            (("a", "b", "a", "b", "a", "b"), 1),
            (("a", "a", "b", "c", "b", "c"), 2),
            (("a", "b", "a", "c"), 0),
        ],
    )
    def test_when_tool_sequence_repeats_back_to_back_expect_one_loop_per_run(
        self, names: tuple[str, ...], loops: int
    ) -> None:
        assert EfficiencyReport.from_trace(tool_sequence(*names)).loops_detected == loops

    def test_when_repeated_sequence_exceeds_max_period_expect_no_loop(self) -> None:
        names = tuple(f"tool_{index}" for index in range(11))

        assert EfficiencyReport.from_trace(tool_sequence(*names, *names)).loops_detected == 0

    def test_when_first_model_step_has_no_ttft_expect_unknown_ttft(self) -> None:
        trace = EvaluationTrace(steps=(a_model_step(0), a_model_step(1, ttft_ms=50)))

        assert EfficiencyReport.from_trace(trace).ttft_ms is None
