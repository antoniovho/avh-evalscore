from uuid import UUID

from evalscore.application.ports.input.prompts.get_prompt_version_port import (
    GetPromptVersionPort,
)
from evalscore.application.ports.output.persistence.prompts.prompt_repository_port import (
    PromptRepositoryPort,
)
from evalscore.application.use_cases.prompts.get_prompt_use_case import GetPromptUseCase
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.prompts.prompt import PromptVersion


class GetPromptVersionUseCase(GetPromptVersionPort):
    """Retrieve one version of a prompt."""

    def __init__(self, prompt_repository: PromptRepositoryPort) -> None:
        self._prompt_repository = prompt_repository

    async def execute(self, prompt_id: UUID, version: int) -> PromptVersion:
        """Return the version or raise when the prompt or the version does not exist."""
        await GetPromptUseCase(self._prompt_repository).execute(prompt_id)
        prompt_version = await self._prompt_repository.find_version(prompt_id, version)
        if prompt_version is None:
            raise EntityNotFoundError("prompt version", str(version), scope=f"prompt {prompt_id}")
        return prompt_version
