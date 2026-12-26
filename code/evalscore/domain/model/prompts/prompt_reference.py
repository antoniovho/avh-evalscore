"""Prompt references from LITELLM targets and the versions pinned when a run is scheduled."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_template import PromptMessage, render_messages

MAX_PROMPT_TEMPLATE_LENGTH = 200_000
_PROMPT_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,254}")
_VERSION_SUFFIX = re.compile(r"\.v\d+$")


def is_valid_prompt_identifier(prompt_id: str) -> bool:
    """Tell whether a value can identify a prompt in any registry."""
    return _PROMPT_ID_PATTERN.fullmatch(prompt_id) is not None


class PromptSource(StrEnum):
    """Registry that holds a prompt."""

    LOCAL = "LOCAL"
    LITELLM = "LITELLM"


@dataclass(frozen=True)
class PromptRef:
    """Prompt applied by a target; without version the latest one is pinned per run."""

    source: PromptSource
    prompt_id: str
    version: int | None = None

    def __post_init__(self) -> None:
        if not _PROMPT_ID_PATTERN.fullmatch(self.prompt_id):
            raise ValidationError("prompt reference promptId is invalid")
        if self.version is not None and self.version < 1:
            raise ValidationError("prompt reference version must be positive")
        if self.source is PromptSource.LOCAL:
            try:
                UUID(self.prompt_id)
            except ValueError as error:
                raise ValidationError("a LOCAL prompt reference requires a prompt UUID") from error
        elif _VERSION_SUFFIX.search(self.prompt_id):
            raise ValidationError(
                "a LITELLM prompt reference sets the version in version, not in promptId"
            )

    def pinned(self, version: int) -> "PromptRef":
        """Return the same reference fixed to a resolved version."""
        return PromptRef(source=self.source, prompt_id=self.prompt_id, version=version)


@dataclass(frozen=True)
class PromptSnapshot:
    """Prompt version resolved at schedule time and reused by every attempt of a run."""

    source: PromptSource
    prompt_id: str
    version: int
    resolved_at: datetime
    name: str | None = None
    messages: tuple[PromptMessage, ...] | None = None
    template: str | None = None
    variables: tuple[str, ...] = ()
    content_sha256: str | None = None

    def __post_init__(self) -> None:
        if self.version < 1:
            raise ValidationError("prompt snapshot version must be positive")
        if self.source is PromptSource.LOCAL and not self.messages:
            raise ValidationError("a LOCAL prompt snapshot requires its messages")
        if self.template is not None and len(self.template) > MAX_PROMPT_TEMPLATE_LENGTH:
            raise ValidationError(
                f"prompt template cannot exceed {MAX_PROMPT_TEMPLATE_LENGTH} characters"
            )

    def render(self, variables: Mapping[str, object]) -> tuple[PromptMessage, ...]:
        """Render the LOCAL template messages with the variables of a case."""
        if self.messages is None:
            raise ValidationError("only LOCAL prompt snapshots can be rendered")
        return render_messages(self.messages, variables)

    def missing_variables(self, variables: Mapping[str, object]) -> tuple[str, ...]:
        """Return template variables a LOCAL case does not provide."""
        if self.source is not PromptSource.LOCAL:
            return ()
        return tuple(name for name in self.variables if name not in variables)
