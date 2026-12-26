"""Application persistence adapter for prompts and their versions."""

from uuid import UUID

from evalscore.application.ports.output.persistence.prompts.prompt_repository_port import (
    PromptRepositoryPort,
)
from evalscore.application.queries.prompts import (
    ListPromptsQuery,
    ListPromptVersionsQuery,
    PromptPage,
    PromptVersionPage,
)
from evalscore.domain.model.prompts.prompt import Prompt, PromptVersion
from evalscore.infrastructure.adapters.output.prompts.persistence.mappers.prompt_persistence_mapper import (  # noqa: E501
    prompt_from_record,
    prompt_to_record,
    version_from_record,
    version_to_record,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.repositories.prompt_repository import (  # noqa: E501
    PromptRepository,
)


class PromptPersistenceAdapter(PromptRepositoryPort):
    """Adapt the Prompt persistence port to its PostgreSQL repository."""

    def __init__(self, repository: PromptRepository) -> None:
        self._repository = repository

    async def save(self, prompt: Prompt, version: PromptVersion | None = None) -> Prompt:
        record = await self._repository.save(
            prompt_to_record(prompt), version_to_record(version) if version is not None else None
        )
        return prompt_from_record(record)

    async def find_by_id(self, identifier: UUID) -> Prompt | None:
        record = await self._repository.find_by_id(identifier)
        return prompt_from_record(record) if record is not None else None

    async def find_page(self, query: ListPromptsQuery) -> PromptPage:
        records, total = await self._repository.find_page(query)
        return PromptPage(
            data=tuple(prompt_from_record(record) for record in records),
            offset=query.offset,
            limit=query.limit,
            total=total,
        )

    async def find_version(self, prompt_id: UUID, version: int) -> PromptVersion | None:
        record = await self._repository.find_version(prompt_id, version)
        return version_from_record(record) if record is not None else None

    async def find_versions_page(self, query: ListPromptVersionsQuery) -> PromptVersionPage:
        records, total = await self._repository.find_versions_page(query)
        return PromptVersionPage(
            data=tuple(version_from_record(record) for record in records),
            offset=query.offset,
            limit=query.limit,
            total=total,
        )
