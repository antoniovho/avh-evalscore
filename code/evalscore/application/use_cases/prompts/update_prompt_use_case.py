from uuid import UUID

from evalscore.application.commands.prompts import UpdatePromptCommand
from evalscore.application.ports.input.prompts.update_prompt_port import UpdatePromptPort
from evalscore.application.ports.output.persistence.prompts.prompt_repository_port import (
    PromptRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.use_cases.prompts.get_prompt_use_case import GetPromptUseCase
from evalscore.domain.model.prompts.prompt import Prompt


class UpdatePromptUseCase(UpdatePromptPort):
    """Replace the metadata of a prompt; its versions never change."""

    def __init__(self, prompt_repository: PromptRepositoryPort, clock: ClockPort) -> None:
        self._prompt_repository = prompt_repository
        self._clock = clock

    async def execute(self, prompt_id: UUID, command: UpdatePromptCommand) -> Prompt:
        """Persist the renamed prompt."""
        prompt = await GetPromptUseCase(self._prompt_repository).execute(prompt_id)
        prompt.rename(command.name, command.description, self._clock.now())
        return await self._prompt_repository.save(prompt)
