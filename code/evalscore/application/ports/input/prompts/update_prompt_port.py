from typing import Protocol
from uuid import UUID

from evalscore.application.commands.prompts import UpdatePromptCommand
from evalscore.domain.model.prompts.prompt import Prompt


class UpdatePromptPort(Protocol):
    """Inbound port for replacing prompt metadata."""

    async def execute(self, prompt_id: UUID, command: UpdatePromptCommand) -> Prompt:
        """Persist and return the updated prompt."""
        ...
