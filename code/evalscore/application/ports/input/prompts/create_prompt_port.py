from typing import Protocol

from evalscore.application.commands.prompts import CreatePromptCommand
from evalscore.domain.model.prompts.prompt import Prompt


class CreatePromptPort(Protocol):
    """Inbound port for creating a prompt with its first version."""

    async def execute(self, command: CreatePromptCommand) -> Prompt:
        """Create and return the prompt."""
        ...
