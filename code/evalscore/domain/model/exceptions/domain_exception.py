"""Base exception for structured domain failures."""

from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


class DomainException(Exception):
    """Base class for expected domain failures."""

    def __init__(
        self,
        error: DomainError,
        origin: ErrorOrigin,
        error_description: str | None = None,
        provider_name: str | None = None,
    ) -> None:
        self.error_description = error.message if error_description is None else error_description
        super().__init__(self.error_description)
        self.code = error.code
        self.origin = origin
        self.provider_name = provider_name
