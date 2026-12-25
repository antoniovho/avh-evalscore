"""Failure caused by an evaluation result that breaks its invariants."""

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


class InvalidEvaluationResultError(DomainException):
    """Raised when the system produces an inconsistent evaluation result.

    Results come from the target, the engine and the judge, never from client input.
    """

    def __init__(self, error_description: str) -> None:
        super().__init__(
            error=DomainError.INVALID_EVALUATION_RESULT,
            origin=ErrorOrigin.INTERNAL,
            error_description=error_description,
        )
