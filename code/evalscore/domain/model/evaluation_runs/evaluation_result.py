"""Normalized scores and deterministic trajectory validation evidence."""

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.evaluations.evaluation_case import TrajectoryStepExpectation
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    UsageTotals,
    bound_text,
)

MAX_ERROR_MESSAGE_LENGTH = 1000


class EvaluationResultStatus(StrEnum):
    """Outcome of one evaluated attempt."""

    PASSED = "PASSED"
    FAILED = "FAILED"
    ERROR = "ERROR"


class EvaluationResultErrorCode(StrEnum):
    """Stage of the attempt that prevented it from being evaluated."""

    TARGET_INVOCATION_ERROR = "TARGET_INVOCATION_ERROR"
    EVALUATION_ENGINE_ERROR = "EVALUATION_ENGINE_ERROR"


@dataclass(frozen=True)
class ResultUsage:
    """Usage of the target invocation and of the judge for one attempt."""

    target: UsageTotals
    judge: UsageTotals


@dataclass(frozen=True)
class TrajectoryCheck:
    """Deterministic evidence of a trajectory expectation comparison."""

    trace_available: bool
    passed: bool
    missing_expected_steps: tuple[TrajectoryStepExpectation, ...] = ()
    encountered_forbidden_steps: tuple[TrajectoryStepExpectation, ...] = ()


@dataclass(frozen=True)
class EvaluationResult:
    """Normalized result produced by an evaluation engine."""

    identifier: UUID
    run_id: UUID
    case_id: UUID
    attempt: int
    output: str | None
    score: float | None
    passed: bool | None
    reasoning: str | None
    created_at: datetime
    trace: EvaluationTrace | None = None
    trajectory_check: TrajectoryCheck | None = None
    judge_trace: EvaluationTrace | None = None
    error_code: EvaluationResultErrorCode | None = None
    error_message: str | None = None
    output_truncated: bool = False

    def __post_init__(self) -> None:
        if self.attempt < 1:
            raise ValidationError("evaluation result attempt must be positive")
        if self.error_code is not None:
            self._validate_errored()
        else:
            self._validate_evaluated()

    @classmethod
    def errored(
        cls,
        *,
        identifier: UUID,
        run_id: UUID,
        case_id: UUID,
        attempt: int,
        error_code: EvaluationResultErrorCode,
        error: BaseException,
        created_at: datetime,
        output: str | None = None,
        trace: EvaluationTrace | None = None,
    ) -> "EvaluationResult":
        """Build an attempt that could not be evaluated, keeping any evidence gathered."""
        return cls(
            identifier=identifier,
            run_id=run_id,
            case_id=case_id,
            attempt=attempt,
            output=output,
            score=None,
            passed=None,
            reasoning=None,
            created_at=created_at,
            trace=trace,
            error_code=error_code,
            error_message=_error_message(error),
        )

    @property
    def usage(self) -> ResultUsage:
        """Return usage totals computed from the target and judge traces."""
        return ResultUsage(
            target=self.trace.usage_totals() if self.trace is not None else UsageTotals(),
            judge=self.judge_trace.usage_totals()
            if self.judge_trace is not None
            else UsageTotals(),
        )

    @property
    def status(self) -> EvaluationResultStatus:
        """Return the outcome derived from the evaluation verdict or failure."""
        if self.error_code is not None:
            return EvaluationResultStatus.ERROR
        return EvaluationResultStatus.PASSED if self.passed else EvaluationResultStatus.FAILED

    def _validate_errored(self) -> None:
        if self.score is not None or self.passed is not None or self.reasoning is not None:
            raise ValidationError("an errored evaluation result cannot have a verdict")
        if not self.error_message or not self.error_message.strip():
            raise ValidationError("an errored evaluation result requires an error message")
        if len(self.error_message) > MAX_ERROR_MESSAGE_LENGTH:
            raise ValidationError(
                f"evaluation result error message cannot exceed {MAX_ERROR_MESSAGE_LENGTH} "
                "characters"
            )

    def _validate_evaluated(self) -> None:
        if self.score is None or self.passed is None or self.reasoning is None:
            raise ValidationError("an evaluated result requires a score, verdict and reasoning")
        if not 0 <= self.score <= 1:
            raise ValidationError("evaluation result score must be between zero and one")
        if self.error_message is not None:
            raise ValidationError("an evaluated result cannot have an error message")

    def bounded(self, max_chars: int) -> "EvaluationResult":
        """Return the result with output and traces bounded to ``max_chars`` per field."""
        output, output_cut = bound_text(self.output, max_chars)
        return replace(
            self,
            output=output,
            output_truncated=self.output_truncated or output_cut,
            trace=self.trace.bounded(max_chars) if self.trace is not None else None,
            judge_trace=(
                self.judge_trace.bounded(max_chars) if self.judge_trace is not None else None
            ),
        )

    def with_trace(self, trace: EvaluationTrace | None) -> "EvaluationResult":
        """Return the immutable result enriched with target execution evidence."""
        return replace(self, trace=trace)

    def with_judge_trace(self, judge_trace: EvaluationTrace | None) -> "EvaluationResult":
        """Return the immutable result enriched with sanitized judge evidence."""
        return replace(self, judge_trace=judge_trace)

    def with_trajectory_check(self, trajectory_check: TrajectoryCheck) -> "EvaluationResult":
        """Combine deterministic trajectory validation with the evaluator verdict."""
        if trajectory_check.passed or self.status is EvaluationResultStatus.ERROR:
            return replace(self, trajectory_check=trajectory_check)
        missing = ", ".join(
            f"{step.kind.value}:{step.name}" for step in trajectory_check.missing_expected_steps
        )
        forbidden = ", ".join(
            f"{step.kind.value}:{step.name}"
            for step in trajectory_check.encountered_forbidden_steps
        )
        details = []
        if not trajectory_check.trace_available:
            details.append("target did not provide a trace")
        if missing:
            details.append(f"missing expected steps: {missing}")
        if forbidden:
            details.append(f"forbidden steps encountered: {forbidden}")
        return replace(
            self,
            score=0,
            passed=False,
            reasoning=f"{self.reasoning} Trajectory validation failed: {'; '.join(details)}.",
            trajectory_check=trajectory_check,
        )


def _error_message(error: BaseException) -> str:
    """Describe a failure by type and message, bounded to the persisted maximum."""
    detail = str(error).strip()
    message = f"{type(error).__name__}: {detail}" if detail else type(error).__name__
    bounded, _ = bound_text(message, MAX_ERROR_MESSAGE_LENGTH)
    return bounded or message
