from dataclasses import dataclass

from evalscore.domain.model.prompts.prompt import PromptVersionOrigin
from evalscore.domain.model.prompts.prompt_template import PromptMessage


@dataclass(frozen=True)
class CreatePromptCommand:
    """Create a prompt together with its first version."""

    name: str
    description: str | None
    messages: tuple[PromptMessage, ...]
    origin: PromptVersionOrigin = PromptVersionOrigin.MANUAL
    notes: str | None = None
    author: str | None = None


@dataclass(frozen=True)
class UpdatePromptCommand:
    """Fully resolved metadata for an existing prompt."""

    name: str
    description: str | None


@dataclass(frozen=True)
class CreatePromptVersionCommand:
    """Append a new immutable version to a prompt."""

    messages: tuple[PromptMessage, ...]
    origin: PromptVersionOrigin = PromptVersionOrigin.MANUAL
    notes: str | None = None
    author: str | None = None
