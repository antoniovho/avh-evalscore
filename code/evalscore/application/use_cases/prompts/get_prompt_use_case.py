from uuid import UUID

from evalscore.application.ports.input.prompts.get_prompt_port import GetPromptPort
from evalscore.application.ports.output.persistence.prompts.prompt_repository_port import (
    PromptRepositoryPort,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.prompts.prompt import Prompt


class GetPromptUseCase(GetPromptPort):
    """Retrieve one prompt."""

    def __init__(self, prompt_repository: PromptRepositoryPort) -> None:
        self._prompt_repository = prompt_repository

    async def execute(self, prompt_id: UUID) -> Prompt:
        """Return a prompt or raise when it does not exist."""
        prompt = await self._prompt_repository.find_by_id(prompt_id)
        if prompt is None:
            raise EntityNotFoundError("prompt", str(prompt_id))
        return prompt
