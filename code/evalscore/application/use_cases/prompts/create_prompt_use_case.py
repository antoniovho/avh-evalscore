from evalscore.application.commands.prompts import CreatePromptCommand
from evalscore.application.ports.input.prompts.create_prompt_port import CreatePromptPort
from evalscore.application.ports.output.persistence.prompts.prompt_repository_port import (
    PromptRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.ports.output.system.identifier_generator_port import (
    IdentifierGeneratorPort,
)
from evalscore.domain.model.prompts.prompt import Prompt


class CreatePromptUseCase(CreatePromptPort):
    """Create a prompt together with its version 1."""

    def __init__(
        self,
        prompt_repository: PromptRepositoryPort,
        clock: ClockPort,
        identifier_generator: IdentifierGeneratorPort,
    ) -> None:
        self._prompt_repository = prompt_repository
        self._clock = clock
        self._identifier_generator = identifier_generator

    async def execute(self, command: CreatePromptCommand) -> Prompt:
        """Persist the prompt and its first version atomically."""
        created_at = self._clock.now()
        prompt = Prompt(
            identifier=self._identifier_generator.new(),
            name=command.name,
            description=command.description,
            latest_version=0,
            created_at=created_at,
            updated_at=created_at,
        )
        version = prompt.add_version(
            messages=command.messages,
            origin=command.origin,
            created_at=created_at,
            notes=command.notes,
            author=command.author,
        )
        return await self._prompt_repository.save(prompt, version)
