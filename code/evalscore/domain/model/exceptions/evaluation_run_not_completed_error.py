"""Failure caused by comparing or gating a run that has not completed."""

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


class EvaluationRunNotCompletedError(DomainException):
    """Raised when a comparison, baseline or gate needs a COMPLETED run."""

    def __init__(self, run_id: str, status: str) -> None:
        super().__init__(
            error=DomainError.EVALUATION_RUN_NOT_COMPLETED,
            origin=ErrorOrigin.USER,
            error_description=f"evaluation run '{run_id}' is {status}, not COMPLETED",
        )
