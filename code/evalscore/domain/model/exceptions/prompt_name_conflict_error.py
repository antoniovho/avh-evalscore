"""Failure caused by a prompt name already used by another prompt."""

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


class PromptNameConflictError(DomainException):
    """Raised when a prompt is created or renamed with a name that is already taken."""

    def __init__(self, name: str) -> None:
        super().__init__(
            error=DomainError.PROMPT_NAME_CONFLICT,
            origin=ErrorOrigin.USER,
            error_description=f"a prompt named '{name}' already exists",
        )
