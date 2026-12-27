from typing import Protocol

from evalscore.application.services.prompts import RemotePrompt
from evalscore.domain.model.evaluations.evaluation import TargetKind


class GetTargetProfilePromptPort(Protocol):
    """Inbound port for reading one prompt of a target profile."""

    async def execute(self, kind: TargetKind, profile: str, prompt_id: str) -> RemotePrompt:
        """Return one prompt read live from the profile provider."""
        ...
