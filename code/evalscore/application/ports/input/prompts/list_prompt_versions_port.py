from typing import Protocol

from evalscore.application.queries.prompts import ListPromptVersionsQuery, PromptVersionPage


class ListPromptVersionsPort(Protocol):
    """Inbound port for listing the versions of a prompt."""

    async def execute(self, query: ListPromptVersionsQuery) -> PromptVersionPage:
        """Return one page of versions."""
        ...
