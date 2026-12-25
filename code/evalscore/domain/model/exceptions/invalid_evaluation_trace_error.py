"""Failure caused by an execution trace that breaks its invariants."""

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


class InvalidEvaluationTraceError(DomainException):
    """Raised when a target or judge trace is inconsistent.

    Traces are recorded from target and judge calls, never from client input.
    """

    def __init__(self, error_description: str) -> None:
        super().__init__(
            error=DomainError.INVALID_EVALUATION_TRACE,
            origin=ErrorOrigin.INTERNAL,
            error_description=error_description,
        )
