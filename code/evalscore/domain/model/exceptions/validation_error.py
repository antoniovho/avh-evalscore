"""Failure caused by a domain invariant violation."""

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


class ValidationError(DomainException):
    """Raised when a value violates a domain invariant."""

    def __init__(self, error_description: str | None = None) -> None:
        super().__init__(
            error=DomainError.VALIDATION_ERROR,
            origin=ErrorOrigin.USER,
            error_description=error_description,
        )
