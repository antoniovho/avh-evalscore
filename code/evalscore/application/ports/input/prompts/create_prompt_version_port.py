from typing import Protocol
from uuid import UUID

from evalscore.application.commands.prompts import CreatePromptVersionCommand
from evalscore.domain.model.prompts.prompt import PromptVersion


class CreatePromptVersionPort(Protocol):
    """Inbound port for appending a version to a prompt."""

    async def execute(self, prompt_id: UUID, command: CreatePromptVersionCommand) -> PromptVersion:
        """Create and return the new version."""
        ...
