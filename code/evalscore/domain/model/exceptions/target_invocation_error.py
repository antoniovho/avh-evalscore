"""Failure of a target invocation that keeps the evidence gathered before it failed."""

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace


class TargetInvocationError(DomainException):
    """Raised when a target stops without an answer, such as an agent hitting its turn limit."""

    def __init__(self, error_description: str, trace: EvaluationTrace) -> None:
        super().__init__(
            error=DomainError.TARGET_INVOCATION_FAILED,
            origin=ErrorOrigin.PROVIDER,
            error_description=error_description,
        )
        self.trace = trace
