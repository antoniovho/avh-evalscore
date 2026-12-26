from typing import Protocol

from evalscore.application.services.prompts import ProfilePrompts
from evalscore.domain.model.evaluations.evaluation import TargetKind


class ListTargetProfilePromptsPort(Protocol):
    """Inbound port for reading the prompts of one target profile."""

    async def execute(self, kind: TargetKind, profile: str) -> ProfilePrompts:
        """Return the prompts visible to a target profile."""
        ...
