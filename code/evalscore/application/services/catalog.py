"""Provider-neutral catalog values: configured profiles and their visible models."""

from dataclasses import dataclass
from enum import StrEnum

from evalscore.application.services.availability import AvailabilityStatus
from evalscore.domain.model.evaluations.evaluation import TargetKind


class JudgeProvider(StrEnum):
    """Provider used to build the LLM-as-a-judge model of a judge profile."""

    LITELLM = "LITELLM"
    OPENAI = "OPENAI"
    AZURE_OPENAI = "AZURE_OPENAI"
    OLLAMA = "OLLAMA"


@dataclass(frozen=True)
class JudgeProfileDescriptor:
    """A configured judge profile without its secrets."""

    name: str
    provider: JudgeProvider


@dataclass(frozen=True)
class TargetProfileDescriptor:
    """A configured target profile without its secrets."""

    name: str
    kind: TargetKind

    @property
    def model_selection(self) -> bool:
        """Whether targets using this profile must select a model."""
        return self.kind is not TargetKind.HTTP


@dataclass(frozen=True)
class ProfileModels:
    """Models visible to one profile, as reported live by its provider."""

    profile: str
    status: AvailabilityStatus
    models: tuple[str, ...] = ()
    detail: str | None = None
