"""Failure caused by an invalid evaluation-run transition."""

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


class InvalidRunTransitionError(DomainException):
    """Raised when an evaluation run cannot change to the requested state."""

    def __init__(self, current_status: str, target_status: str) -> None:
        super().__init__(
            error=DomainError.INVALID_RUN_TRANSITION,
            origin=ErrorOrigin.USER,
            error_description=f"cannot transition from {current_status} to {target_status}",
        )
