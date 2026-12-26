"""Per-metric scores, their aggregate and deterministic trajectory validation evidence."""

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from functools import reduce
from uuid import UUID

from evalscore.domain.model.evaluation_runs.decision_audit import (
    MAX_DECISION_AUDIT_ENTRIES,
    DecisionAuditEntry,
)
from evalscore.domain.model.evaluations.evaluation_case import TrajectoryStepExpectation
from evalscore.domain.model.evaluations.metric_catalog import MetricKind
from evalscore.domain.model.evaluations.scorecard import (
    MAX_SCORECARD_METRICS,
    MetricSpec,
    Scorecard,
)
from evalscore.domain.model.exceptions.invalid_evaluation_result_error import (
    InvalidEvaluationResultError,
)
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    UsageTotals,
    bound_text,
)
from evalscore.domain.model.traces.trace_efficiency import EfficiencyReport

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


class MetricResultErrorCode(StrEnum):
    """Reason why one metric of an attempt has no score."""

    TARGET_INVOCATION_ERROR = "TARGET_INVOCATION_ERROR"
    EVALUATION_ENGINE_ERROR = "EVALUATION_ENGINE_ERROR"
    CASE_REQUIREMENTS_NOT_MET = "CASE_REQUIREMENTS_NOT_MET"
    METRIC_EVALUATION_ERROR = "METRIC_EVALUATION_ERROR"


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
class EvaluationMetricResult:
    """Outcome of one scorecard metric for one attempt."""

    metric_id: str
    kind: MetricKind
    score: float | None
    passed: bool | None
    reasoning: str | None
    judge_trace: EvaluationTrace | None = None
    error_code: MetricResultErrorCode | None = None
    error_message: str | None = None
    decision_audit: tuple[DecisionAuditEntry, ...] = ()

    def __post_init__(self) -> None:
        if self.error_code is not None:
            _validate_errored(self.score, self.passed, self.reasoning, self.error_message)
        else:
            _validate_evaluated(self.score, self.passed, self.reasoning, self.error_message)
        if len(self.decision_audit) > MAX_DECISION_AUDIT_ENTRIES:
            raise InvalidEvaluationResultError(
                f"a metric result keeps at most {MAX_DECISION_AUDIT_ENTRIES} decision audit entries"
            )

    @classmethod
    def errored(
        cls,
        metric: MetricSpec,
        error_code: MetricResultErrorCode,
        error: BaseException | str,
        judge_trace: EvaluationTrace | None = None,
    ) -> "EvaluationMetricResult":
        """Build a metric outcome without a score, keeping any judge evidence gathered."""
        return cls(
            metric_id=metric.identifier,
            kind=metric.kind,
            score=None,
            passed=None,
            reasoning=None,
            judge_trace=judge_trace,
            error_code=error_code,
            error_message=_error_message(error),
        )

    @property
    def status(self) -> EvaluationResultStatus:
        """Return the outcome derived from the metric verdict or failure."""
        if self.error_code is not None:
            return EvaluationResultStatus.ERROR
        return EvaluationResultStatus.PASSED if self.passed else EvaluationResultStatus.FAILED

    @property
    def judge_usage(self) -> UsageTotals:
        """Return the judge usage of this metric."""
        return self.judge_trace.usage_totals() if self.judge_trace is not None else UsageTotals()

    @property
    def judge_cost_usd(self) -> float | None:
        """Return the reported judge cost of this metric, or ``None`` when unknown."""
        return self.judge_usage.cost_usd

    def bounded(self, max_chars: int) -> "EvaluationMetricResult":
        """Return the metric outcome with its judge trace bounded to ``max_chars``."""
        if self.judge_trace is None:
            return self
        return replace(self, judge_trace=self.judge_trace.bounded(max_chars))


@dataclass(frozen=True)
class EvaluationResult:
    """Outcome of one attempt: per-metric scores and their informational aggregate."""

    identifier: UUID
    run_id: UUID
    case_id: UUID
    attempt: int
    output: str | None
    score: float | None
    passed: bool | None
    reasoning: str | None
    metric_scores: tuple[EvaluationMetricResult, ...]
    created_at: datetime
    trace: EvaluationTrace | None = None
    trajectory_check: TrajectoryCheck | None = None
    error_code: EvaluationResultErrorCode | None = None
    error_message: str | None = None
    output_truncated: bool = False

    def __post_init__(self) -> None:
        if self.attempt < 1:
            raise InvalidEvaluationResultError("evaluation result attempt must be positive")
        if not 1 <= len(self.metric_scores) <= MAX_SCORECARD_METRICS:
            raise InvalidEvaluationResultError(
                f"an evaluation result requires between 1 and {MAX_SCORECARD_METRICS} metric scores"
            )
        if self.error_code is not None:
            _validate_errored(self.score, self.passed, self.reasoning, self.error_message)
        else:
            _validate_evaluated(self.score, self.passed, self.reasoning, self.error_message)
            if any(metric.error_code is not None for metric in self.metric_scores):
                raise InvalidEvaluationResultError(
                    "an evaluated result cannot contain errored metrics"
                )

    @classmethod
    def from_metric_scores(
        cls,
        *,
        identifier: UUID,
        run_id: UUID,
        case_id: UUID,
        attempt: int,
        output: str | None,
        scorecard: Scorecard,
        metric_scores: tuple[EvaluationMetricResult, ...],
        created_at: datetime,
    ) -> "EvaluationResult":
        """Aggregate metric outcomes; any metric error leaves the attempt in ERROR."""
        errored = [metric for metric in metric_scores if metric.error_code is not None]
        common = {
            "identifier": identifier,
            "run_id": run_id,
            "case_id": case_id,
            "attempt": attempt,
            "output": output,
            "metric_scores": metric_scores,
            "created_at": created_at,
        }
        if errored:
            failed = ", ".join(f"{metric.metric_id} ({metric.error_code})" for metric in errored)
            return cls(
                **common,
                score=None,
                passed=None,
                reasoning=None,
                error_code=EvaluationResultErrorCode.EVALUATION_ENGINE_ERROR,
                error_message=_error_message(f"Metrics could not be evaluated: {failed}"),
            )
        specs = {metric.identifier: metric for metric in scorecard.metrics}
        total_weight = sum(specs[metric.metric_id].weight for metric in metric_scores)
        weighted = sum(
            specs[metric.metric_id].weight * (metric.score or 0) for metric in metric_scores
        )
        below = [
            f"{metric.metric_id} ({metric.score:.2f} < {specs[metric.metric_id].threshold:.2f})"
            for metric in metric_scores
            if not metric.passed
        ]
        return cls(
            **common,
            score=min(1.0, max(0.0, weighted / total_weight)),
            passed=not below,
            reasoning=(
                f"Metrics below their thresholds: {', '.join(below)}."
                if below
                else "All configured metrics met their thresholds."
            ),
        )

    @classmethod
    def errored(
        cls,
        *,
        identifier: UUID,
        run_id: UUID,
        case_id: UUID,
        attempt: int,
        scorecard: Scorecard,
        error_code: EvaluationResultErrorCode,
        error: BaseException,
        created_at: datetime,
        output: str | None = None,
        trace: EvaluationTrace | None = None,
    ) -> "EvaluationResult":
        """Build an attempt whose metrics could not run, keeping any evidence gathered."""
        message = _error_message(error)
        return cls(
            identifier=identifier,
            run_id=run_id,
            case_id=case_id,
            attempt=attempt,
            output=output,
            score=None,
            passed=None,
            reasoning=None,
            metric_scores=tuple(
                EvaluationMetricResult.errored(
                    metric, MetricResultErrorCode(error_code.value), message
                )
                for metric in scorecard.metrics
            ),
            created_at=created_at,
            trace=trace,
            error_code=error_code,
            error_message=message,
        )

    @property
    def usage(self) -> ResultUsage:
        """Return usage totals computed from the target and judge traces."""
        return ResultUsage(
            target=self.trace.usage_totals() if self.trace is not None else UsageTotals(),
            judge=reduce(
                UsageTotals.plus,
                (metric.judge_usage for metric in self.metric_scores),
                UsageTotals(),
            ),
        )

    @property
    def efficiency(self) -> EfficiencyReport | None:
        """Return the efficiency of the target trace, when the target reported one."""
        return EfficiencyReport.from_trace(self.trace) if self.trace is not None else None

    @property
    def status(self) -> EvaluationResultStatus:
        """Return the outcome derived from the evaluation verdict or failure."""
        if self.error_code is not None:
            return EvaluationResultStatus.ERROR
        return EvaluationResultStatus.PASSED if self.passed else EvaluationResultStatus.FAILED

    def bounded(self, max_chars: int) -> "EvaluationResult":
        """Return the result with output and traces bounded to ``max_chars`` per field."""
        output, output_cut = bound_text(self.output, max_chars)
        return replace(
            self,
            output=output,
            output_truncated=self.output_truncated or output_cut,
            trace=self.trace.bounded(max_chars) if self.trace is not None else None,
            metric_scores=tuple(metric.bounded(max_chars) for metric in self.metric_scores),
        )

    def with_trace(self, trace: EvaluationTrace | None) -> "EvaluationResult":
        """Return the immutable result enriched with target execution evidence."""
        return replace(self, trace=trace)

    def with_trajectory_check(self, trajectory_check: TrajectoryCheck) -> "EvaluationResult":
        """Combine the trajectory check with the metric verdict; the aggregate score is kept."""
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
            passed=False,
            reasoning=f"{self.reasoning} Trajectory validation failed: {'; '.join(details)}.",
            trajectory_check=trajectory_check,
        )


def _validate_errored(
    score: float | None, passed: bool | None, reasoning: str | None, error_message: str | None
) -> None:
    if score is not None or passed is not None or reasoning is not None:
        raise InvalidEvaluationResultError("an errored evaluation outcome cannot have a verdict")
    if not error_message or not error_message.strip():
        raise InvalidEvaluationResultError(
            "an errored evaluation outcome requires an error message"
        )
    if len(error_message) > MAX_ERROR_MESSAGE_LENGTH:
        raise InvalidEvaluationResultError(
            f"evaluation error message cannot exceed {MAX_ERROR_MESSAGE_LENGTH} characters"
        )


def _validate_evaluated(
    score: float | None, passed: bool | None, reasoning: str | None, error_message: str | None
) -> None:
    if score is None or passed is None or reasoning is None:
        raise InvalidEvaluationResultError(
            "an evaluated outcome requires a score, verdict and reasoning"
        )
    if not 0 <= score <= 1:
        raise InvalidEvaluationResultError("evaluation score must be between zero and one")
    if error_message is not None:
        raise InvalidEvaluationResultError("an evaluated outcome cannot have an error message")


def _error_message(error: BaseException | str) -> str:
    """Describe a failure by type and message, bounded to the persisted maximum."""
    if isinstance(error, str):
        message = error.strip() or "Unknown error"
    else:
        detail = str(error).strip()
        message = f"{type(error).__name__}: {detail}" if detail else type(error).__name__
    bounded, _ = bound_text(message, MAX_ERROR_MESSAGE_LENGTH)
    return bounded or message
