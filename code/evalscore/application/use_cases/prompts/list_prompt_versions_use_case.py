from evalscore.application.ports.input.prompts.list_prompt_versions_port import (
    ListPromptVersionsPort,
)
from evalscore.application.ports.output.persistence.prompts.prompt_repository_port import (
    PromptRepositoryPort,
)
from evalscore.application.queries.prompts import ListPromptVersionsQuery, PromptVersionPage
from evalscore.application.use_cases.prompts.get_prompt_use_case import GetPromptUseCase


class ListPromptVersionsUseCase(ListPromptVersionsPort):
    """List the versions of one prompt."""

    def __init__(self, prompt_repository: PromptRepositoryPort) -> None:
        self._prompt_repository = prompt_repository

    async def execute(self, query: ListPromptVersionsQuery) -> PromptVersionPage:
        """Return one page of versions, or raise when the prompt does not exist."""
        await GetPromptUseCase(self._prompt_repository).execute(query.prompt_id)
        return await self._prompt_repository.find_versions_page(query)
