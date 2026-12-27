from typing import Protocol
from uuid import UUID

from evalscore.domain.model.prompts.prompt import PromptVersion


class GetPromptVersionPort(Protocol):
    """Inbound port for retrieving one prompt version."""

    async def execute(self, prompt_id: UUID, version: int) -> PromptVersion:
        """Return the requested version."""
        ...
