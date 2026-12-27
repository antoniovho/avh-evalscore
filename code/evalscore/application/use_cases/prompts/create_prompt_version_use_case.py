from uuid import UUID

from evalscore.application.commands.prompts import CreatePromptVersionCommand
from evalscore.application.ports.input.prompts.create_prompt_version_port import (
    CreatePromptVersionPort,
)
from evalscore.application.ports.output.persistence.prompts.prompt_repository_port import (
    PromptRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.use_cases.prompts.get_prompt_use_case import GetPromptUseCase
from evalscore.domain.model.prompts.prompt import PromptVersion


class CreatePromptVersionUseCase(CreatePromptVersionPort):
    """Append the next immutable version to a prompt."""

    def __init__(self, prompt_repository: PromptRepositoryPort, clock: ClockPort) -> None:
        self._prompt_repository = prompt_repository
        self._clock = clock

    async def execute(self, prompt_id: UUID, command: CreatePromptVersionCommand) -> PromptVersion:
        """Persist the new version together with the prompt's latest version number."""
        prompt = await GetPromptUseCase(self._prompt_repository).execute(prompt_id)
        version = prompt.add_version(
            messages=command.messages,
            origin=command.origin,
            created_at=self._clock.now(),
            notes=command.notes,
            author=command.author,
        )
        await self._prompt_repository.save(prompt, version)
        return version
