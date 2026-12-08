from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.evaluation_trace import (
    MAX_TRACE_STEPS,
    TRUNCATION_MARKER,
    EvaluationTrace,
    TargetInvocationResult,
    TraceStep,
    TraceStepKind,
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

        with pytest.raises(ValidationError, match="cannot finish before"):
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

    def test_when_trace_exceeds_maximum_steps_expect_validation_error(self) -> None:
        steps = tuple(_a_step(None, None) for _ in range(MAX_TRACE_STEPS + 1))

        with pytest.raises(ValidationError) as raised:
            EvaluationTrace(steps=steps)

        assert str(raised.value) == "evaluation trace cannot exceed 1000 steps"

    def test_when_trace_is_bounded_expect_every_step_bounded(self) -> None:
        trace = EvaluationTrace(steps=(_a_step("x" * 30, None), _a_step("short", None)))

        bounded = trace.bounded(20)

        assert [step.truncated for step in bounded.steps] == [True, False]


class TestTargetInvocationResult:
    def test_when_output_and_trace_are_valid_expect_normalized_result(self) -> None:
        trace = EvaluationTrace(steps=())

        result = TargetInvocationResult(output="Done", trace=trace)

        assert result.output == "Done"
        assert result.trace is trace

    def test_when_output_is_blank_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="cannot be empty"):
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
