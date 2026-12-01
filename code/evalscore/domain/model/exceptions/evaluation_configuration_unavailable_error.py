"""Failure caused by an unavailable evaluation configuration."""

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


class EvaluationConfigurationUnavailableError(DomainException):
    """Raised when a configured judge or LiteLLM target cannot be used."""

    def __init__(self, error_description: str | None = None) -> None:
        super().__init__(
            error=DomainError.EVALUATION_CONFIGURATION_UNAVAILABLE,
            origin=ErrorOrigin.PROVIDER,
            error_description=error_description,
        )
