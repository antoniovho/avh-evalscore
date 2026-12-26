from evalscore.application.ports.input.prompts.list_prompts_port import ListPromptsPort
from evalscore.application.ports.output.persistence.prompts.prompt_repository_port import (
    PromptRepositoryPort,
)
from evalscore.application.queries.prompts import ListPromptsQuery, PromptPage


class ListPromptsUseCase(ListPromptsPort):
    """List prompts."""

    def __init__(self, prompt_repository: PromptRepositoryPort) -> None:
        self._prompt_repository = prompt_repository

    async def execute(self, query: ListPromptsQuery) -> PromptPage:
        """Return one page of persisted prompts."""
        return await self._prompt_repository.find_page(query)
