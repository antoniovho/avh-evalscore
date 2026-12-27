"""Named prompts whose content is kept as immutable, numbered versions."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_template import (
    PromptMessage,
    messages_sha256,
    template_variables,
    validate_messages,
)

MAX_PROMPT_NAME_LENGTH = 255
MAX_PROMPT_TEXT_LENGTH = 5000
MAX_AUTHOR_LENGTH = 255


class PromptVersionOrigin(StrEnum):
    """How a prompt version was produced."""

    MANUAL = "MANUAL"
    OPTIMIZER = "OPTIMIZER"
    IMPORTED = "IMPORTED"


@dataclass(frozen=True)
class PromptVersion:
    """Immutable template content of one prompt version."""

    prompt_id: UUID
    version: int
    messages: tuple[PromptMessage, ...]
    origin: PromptVersionOrigin
    created_at: datetime
    notes: str | None = None
    author: str | None = None
    variables: tuple[str, ...] = field(init=False)
    content_sha256: str = field(init=False)

    def __post_init__(self) -> None:
        if self.version < 1:
            raise ValidationError("prompt version must be positive")
        validate_messages(self.messages)
        _validate_optional_text(self.notes, "prompt version notes", MAX_PROMPT_TEXT_LENGTH)
        _validate_optional_text(self.author, "prompt version author", MAX_AUTHOR_LENGTH)
        object.__setattr__(self, "variables", template_variables(self.messages))
        object.__setattr__(self, "content_sha256", messages_sha256(self.messages))


@dataclass
class Prompt:
    """Aggregate root holding prompt metadata and the number of its latest version."""

    identifier: UUID
    name: str
    description: str | None
    latest_version: int
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        self._validate()

    def rename(self, name: str, description: str | None, updated_at: datetime) -> None:
        """Replace the metadata without touching any version."""
        self.name = name
        self.description = description
        self.updated_at = updated_at
        self._validate()

    def add_version(
        self,
        messages: tuple[PromptMessage, ...],
        origin: PromptVersionOrigin,
        created_at: datetime,
        notes: str | None = None,
        author: str | None = None,
    ) -> PromptVersion:
        """Create the next immutable version and make it the latest."""
        version = PromptVersion(
            prompt_id=self.identifier,
            version=self.latest_version + 1,
            messages=messages,
            origin=origin,
            created_at=created_at,
            notes=notes,
            author=author,
        )
        self.latest_version = version.version
        self.updated_at = created_at
        return version

    def _validate(self) -> None:
        if not self.name.strip():
            raise ValidationError("prompt name cannot be empty")
        if len(self.name) > MAX_PROMPT_NAME_LENGTH:
            raise ValidationError(f"prompt name cannot exceed {MAX_PROMPT_NAME_LENGTH} characters")
        _validate_optional_text(self.description, "prompt description", MAX_PROMPT_TEXT_LENGTH)
        if self.latest_version < 0:
            raise ValidationError("prompt latest version cannot be negative")


def _validate_optional_text(value: str | None, label: str, max_length: int) -> None:
    if value is not None and len(value) > max_length:
        raise ValidationError(f"{label} cannot exceed {max_length} characters")
