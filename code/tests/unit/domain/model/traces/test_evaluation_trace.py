from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin
from evalscore.domain.model.exceptions.invalid_evaluation_trace_error import (
    InvalidEvaluationTraceError,
)
from evalscore.domain.model.traces.evaluation_trace import (
    MAX_STEP_ERROR_LENGTH,
    MAX_TOOL_CALLS_PER_STEP,
    MAX_TRACE_STEPS,
    TRUNCATION_MARKER,
    EvaluationTrace,
    TargetInvocationResult,
    TokenUsage,
    ToolCall,
    TraceStep,
    TraceStepKind,
    UsageTotals,
    bound_text,
)

NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


class TestTraceStep:
    def test_when_metadata_changes_after_creation_expect_step_metadata_is_immutable(self) -> None:
        metadata = {"tool": "github"}
        step = TraceStep(
            kind=TraceStepKind.TOOL,
            name="search_repositories",
            input="{}",
            output="{}",
            started_at=NOW,
            finished_at=NOW,
            metadata=metadata,
        )

        metadata["tool"] = "changed"

        assert dict(step.metadata) == {"tool": "github"}

    def test_when_step_finishes_before_it_starts_expect_validation_error(self) -> None:
        finished_at = NOW - timedelta(seconds=1)

        with pytest.raises(InvalidEvaluationTraceError, match="cannot finish before"):
            TraceStep(
                kind=TraceStepKind.MODEL,
                name="gemini",
                input=None,
                output=None,
                started_at=NOW,
                finished_at=finished_at,
            )


class TestBoundText:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [(None, (None, False)), ("", ("", False)), ("x" * 20, ("x" * 20, False))],
        ids=["none", "empty", "exactly-at-limit"],
    )
    def test_when_text_fits_expect_unchanged_value(
        self, value: str | None, expected: tuple[str | None, bool]
    ) -> None:
        bounded = bound_text(value, 20)

        assert bounded == expected

    def test_when_text_exceeds_limit_expect_marked_prefix_of_exact_limit(self) -> None:
        value = "abcdefghij" * 3

        bounded, truncated = bound_text(value, 20)

        assert truncated is True
        assert bounded == "abcdefgh" + TRUNCATION_MARKER
        assert len(bounded) == 20


class TestTraceStepBounds:
    @pytest.mark.parametrize(
        ("step_input", "step_output", "expected"),
        [
            ("x" * 30, "short", ("x" * 8 + TRUNCATION_MARKER, "short")),
            ("short", "y" * 30, ("short", "y" * 8 + TRUNCATION_MARKER)),
        ],
        ids=["long-input", "long-output"],
    )
    def test_when_step_field_exceeds_limit_expect_bounded_and_flagged(
        self, step_input: str, step_output: str, expected: tuple[str, str]
    ) -> None:
        step = _a_step(step_input, step_output)

        bounded = step.bounded(20)

        assert (bounded.input, bounded.output) == expected
        assert bounded.truncated is True
        assert step.truncated is False

    def test_when_already_truncated_step_fits_expect_same_step_and_flag_kept(self) -> None:
        step = replace(_a_step("short", None), truncated=True)

        bounded = step.bounded(20)

        assert bounded is step
        assert bounded.truncated is True


class TestEvaluationTraceBounds:
    def test_when_trace_has_maximum_steps_expect_valid_trace(self) -> None:
        steps = tuple(_a_step(None, None) for _ in range(MAX_TRACE_STEPS))

        trace = EvaluationTrace(steps=steps)

        assert len(trace.steps) == MAX_TRACE_STEPS

    def test_when_trace_exceeds_maximum_steps_expect_internal_trace_error(self) -> None:
        steps = tuple(_a_step(None, None) for _ in range(MAX_TRACE_STEPS + 1))

        with pytest.raises(InvalidEvaluationTraceError) as raised:
            EvaluationTrace(steps=steps)

        assert str(raised.value) == "evaluation trace cannot exceed 1000 steps"
        assert raised.value.code == "INVALID_EVALUATION_TRACE"
        assert raised.value.origin is ErrorOrigin.INTERNAL

    def test_when_trace_is_bounded_expect_every_step_bounded(self) -> None:
        trace = EvaluationTrace(steps=(_a_step("x" * 30, None), _a_step("short", None)))

        bounded = trace.bounded(20)

        assert [step.truncated for step in bounded.steps] == [True, False]


class TestTraceStepEnrichment:
    @pytest.mark.parametrize(
        ("changes", "message"),
        [
            ({"step_id": ""}, "identifiers must be between 1 and 100"),
            ({"parent_id": "p" * 101}, "identifiers must be between 1 and 100"),
            ({"cost_usd": -0.01}, "cost cannot be negative"),
            ({"ttft_ms": -1}, "time to first token cannot be negative"),
            (
                {"tool_calls": (ToolCall(name="t"),) * (MAX_TOOL_CALLS_PER_STEP + 1)},
                "more than 100 tool calls",
            ),
        ],
        ids=["empty-id", "long-parent-id", "negative-cost", "negative-ttft", "too-many-calls"],
    )
    def test_when_enriched_field_is_invalid_expect_validation_error(
        self, changes: dict[str, object], message: str
    ) -> None:
        step = _a_step(None, None)

        with pytest.raises(InvalidEvaluationTraceError, match=message):
            replace(step, **changes)

    @pytest.mark.parametrize(
        "changes",
        [{"prompt_tokens": -1}, {"cached_tokens": -1}],
        ids=["negative-prompt", "negative-cached"],
    )
    def test_when_token_usage_is_negative_expect_validation_error(
        self, changes: dict[str, int]
    ) -> None:
        usage = TokenUsage(prompt_tokens=1, completion_tokens=1, total_tokens=2)

        with pytest.raises(InvalidEvaluationTraceError, match="token usage cannot be negative"):
            replace(usage, **changes)

    @pytest.mark.parametrize(
        "changes",
        [{"name": " "}, {"name": "n" * 256}, {"call_id": ""}],
        ids=["blank-name", "long-name", "empty-id"],
    )
    def test_when_tool_call_is_invalid_expect_validation_error(
        self, changes: dict[str, str]
    ) -> None:
        call = ToolCall(name="get_order", call_id="call-1")

        with pytest.raises(InvalidEvaluationTraceError):
            replace(call, **changes)

    def test_when_step_error_is_too_long_expect_bounded_copy(self) -> None:
        error = "e" * (MAX_STEP_ERROR_LENGTH + 1)

        step = replace(_a_step(None, None), error=error)

        assert step.error is not None and len(step.error) == MAX_STEP_ERROR_LENGTH
        assert step.error.endswith(TRUNCATION_MARKER)

    def test_when_tool_call_arguments_exceed_limit_expect_bounded_and_flagged(self) -> None:
        step = replace(
            _a_step("short", None),
            tool_calls=(ToolCall(name="search", arguments="a" * 30, call_id="call-1"),),
        )

        bounded = step.bounded(20)

        assert bounded.tool_calls[0].arguments == "a" * 8 + TRUNCATION_MARKER
        assert bounded.tool_calls[0].call_id == "call-1"
        assert bounded.truncated is True


class TestUsageTotals:
    def test_when_trace_has_model_steps_expect_tokens_and_reported_cost_summed(self) -> None:
        model = replace(
            _a_step(None, None),
            usage=TokenUsage(
                prompt_tokens=100, completion_tokens=20, total_tokens=120, cached_tokens=10
            ),
            cost_usd=0.25,
        )
        unpriced = replace(
            model,
            usage=TokenUsage(prompt_tokens=5, completion_tokens=5, total_tokens=10),
            cost_usd=None,
        )
        tool = replace(_a_step(None, None), kind=TraceStepKind.TOOL, cost_usd=9.0)
        trace = EvaluationTrace(steps=(model, unpriced, replace(model, usage=None), tool))

        totals = trace.usage_totals()

        assert totals == UsageTotals(
            model_calls=3,
            prompt_tokens=105,
            completion_tokens=25,
            total_tokens=130,
            cached_tokens=10,
            cost_usd=0.5,
        )

    def test_when_no_step_reports_cost_expect_null_cost(self) -> None:
        trace = EvaluationTrace(steps=(_a_step(None, None),))

        totals = trace.usage_totals()

        assert totals == UsageTotals(model_calls=1)


class TestTargetInvocationResult:
    def test_when_output_and_trace_are_valid_expect_normalized_result(self) -> None:
        trace = EvaluationTrace(steps=())

        result = TargetInvocationResult(output="Done", trace=trace)

        assert result.output == "Done"
        assert result.trace is trace

    def test_when_output_is_blank_expect_validation_error(self) -> None:
        with pytest.raises(InvalidEvaluationTraceError, match="cannot be empty"):
            TargetInvocationResult(output=" ")


def _a_step(step_input: str | None, step_output: str | None) -> TraceStep:
    return TraceStep(
        kind=TraceStepKind.MODEL,
        name="openai/gpt-4.1-mini",
        input=step_input,
        output=step_output,
        started_at=NOW,
        finished_at=NOW,
    )
