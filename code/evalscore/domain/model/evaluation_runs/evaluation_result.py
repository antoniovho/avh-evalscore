"""Normalized scores and deterministic trajectory validation evidence."""

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from evalscore.domain.model.evaluations.evaluation_case import TrajectoryStepExpectation
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace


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
    score: float
    passed: bool
    reasoning: str
    created_at: datetime
    trace: EvaluationTrace | None = None
    trajectory_check: TrajectoryCheck | None = None
    judge_trace: EvaluationTrace | None = None

    def __post_init__(self) -> None:
        if self.attempt < 1:
            raise ValidationError("evaluation result attempt must be positive")
        if not 0 <= self.score <= 1:
            raise ValidationError("evaluation result score must be between zero and one")

    def with_trace(self, trace: EvaluationTrace | None) -> "EvaluationResult":
        """Return the immutable result enriched with target execution evidence."""
        return replace(self, trace=trace)

    def with_judge_trace(self, judge_trace: EvaluationTrace | None) -> "EvaluationResult":
        """Return the immutable result enriched with sanitized judge evidence."""
        return replace(self, judge_trace=judge_trace)

    def with_trajectory_check(self, trajectory_check: TrajectoryCheck) -> "EvaluationResult":
        """Combine deterministic trajectory validation with the evaluator verdict."""
        if trajectory_check.passed:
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
