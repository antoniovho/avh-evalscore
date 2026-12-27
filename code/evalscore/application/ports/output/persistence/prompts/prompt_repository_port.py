from typing import Protocol
from uuid import UUID

from evalscore.application.queries.prompts import (
    ListPromptsQuery,
    ListPromptVersionsQuery,
    PromptPage,
    PromptVersionPage,
)
from evalscore.domain.model.prompts.prompt import Prompt, PromptVersion


class PromptRepositoryPort(Protocol):
    """Persistence contract for prompts and their immutable versions."""

    async def save(self, prompt: Prompt, version: PromptVersion | None = None) -> Prompt:
        """Persist prompt metadata and, atomically, a new version when given.

        Raises ``PromptNameConflictError`` when another prompt already uses the name.
        """
        ...

    async def find_by_id(self, identifier: UUID) -> Prompt | None:
        """Find a prompt by identifier."""
        ...

    async def find_page(self, query: ListPromptsQuery) -> PromptPage:
        """Find a filtered, ordered page of prompts and its matching total."""
        ...

    async def find_version(self, prompt_id: UUID, version: int) -> PromptVersion | None:
        """Find one version of a prompt."""
        ...

    async def find_versions_page(self, query: ListPromptVersionsQuery) -> PromptVersionPage:
        """Find an ordered page of the versions of one prompt and its total."""
        ...
