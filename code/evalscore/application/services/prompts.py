"""Provider-neutral values describing prompts held by a remote registry."""

from dataclasses import dataclass
from datetime import datetime

from evalscore.application.services.availability import AvailabilityStatus


@dataclass(frozen=True)
class RemotePromptDescriptor:
    """A prompt visible to a target profile in its provider registry."""

    identifier: str
    version: int | None = None
    prompt_type: str | None = None
    environment: str | None = None
    updated_at: datetime | None = None


@dataclass(frozen=True)
class ProfilePrompts:
    """Prompts visible to one target profile, as reported live by its provider."""

    profile: str
    status: AvailabilityStatus
    prompts: tuple[RemotePromptDescriptor, ...] = ()
    detail: str | None = None


@dataclass(frozen=True)
class RemotePrompt:
    """One prompt version read live from the provider of a target profile."""

    profile: str
    identifier: str
    version: int
    prompt_type: str | None = None
    template: str | None = None
    environments: tuple[str, ...] = ()
