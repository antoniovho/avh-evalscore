from typing import Protocol

from evalscore.application.queries.prompts import ListPromptsQuery, PromptPage


class ListPromptsPort(Protocol):
    """Inbound port for listing prompts."""

    async def execute(self, query: ListPromptsQuery) -> PromptPage:
        """Return one page of prompts."""
        ...
