from datetime import UTC, datetime, timedelta

import pytest

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TargetInvocationResult,
    TraceStep,
    TraceStepKind,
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


class TestTargetInvocationResult:
    def test_when_output_and_trace_are_valid_expect_normalized_result(self) -> None:
        trace = EvaluationTrace(steps=())

        result = TargetInvocationResult(output="Done", trace=trace)

        assert result.output == "Done"
        assert result.trace is trace

    def test_when_output_is_blank_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="cannot be empty"):
            TargetInvocationResult(output=" ")
