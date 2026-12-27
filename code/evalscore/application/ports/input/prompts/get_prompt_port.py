from typing import Protocol
from uuid import UUID

from evalscore.domain.model.prompts.prompt import Prompt


class GetPromptPort(Protocol):
    """Inbound port for retrieving one prompt."""

    async def execute(self, prompt_id: UUID) -> Prompt:
        """Return the requested prompt."""
        ...
