"""Case-weighted reliability without replacement, including errors as failures."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from evalscore.domain.model.analysis.run_statistics import RunStatistics
from evalscore.domain.model.analysis.statistics import mean, pass_at_k, pass_hat_k
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.exceptions.validation_error import ValidationError


@dataclass(frozen=True)
class CaseReliability:
    case_id: UUID
    attempts: int
    passed: int
    pass_at_k: float
    pass_hat_k: float


@dataclass(frozen=True)
class RunReliability:
    run_id: UUID
    k: int
    pass_at_k: float | None
    pass_hat_k: float | None
    cases: tuple[CaseReliability, ...]


def build_reliability(run_id: UUID, results: Sequence[EvaluationResult], k: int) -> RunReliability:
    """Reject insufficient samples instead of silently reducing the requested k."""
    if k < 1:
        raise ValidationError("k must be positive")
    stats = RunStatistics.from_results(results)
    if any(case.attempts < k for case in stats.cases.values()):
        raise ValidationError("k cannot exceed the number of attempts of any case")
    cases = tuple(
        CaseReliability(
            case.case_id,
            case.attempts,
            case.passed,
            pass_at_k(case.attempts, case.passed, k),
            pass_hat_k(case.attempts, case.passed, k),
        )
        for case in sorted(stats.cases.values(), key=lambda case: str(case.case_id))
    )
    return RunReliability(
        run_id,
        k,
        mean([case.pass_at_k for case in cases]) if cases else None,
        mean([case.pass_hat_k for case in cases]) if cases else None,
        cases,
    )
