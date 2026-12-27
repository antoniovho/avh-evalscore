"""SQLAlchemy repository for Prompt persistence DTOs."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from evalscore.application.queries.pagination import SortOrder
from evalscore.application.queries.prompts import (
    ListPromptsQuery,
    ListPromptVersionsQuery,
    PromptSortBy,
)
from evalscore.domain.model.exceptions.prompt_name_conflict_error import PromptNameConflictError
from evalscore.infrastructure.adapters.output.commons.persistence.pagination import read_page
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.dtos.prompt_dto import (
    PROMPT_NAME_CONSTRAINT,
    PromptRecord,
    PromptVersionRecord,
)


class PromptRepository:
    """Persist and retrieve Prompt DTOs without exposing domain objects."""

    def __init__(self, session_provider: PostgresSessionProvider) -> None:
        self._session_provider = session_provider

    async def save(
        self, record: PromptRecord, version: PromptVersionRecord | None = None
    ) -> PromptRecord:
        """Upsert prompt metadata and insert a new version in the same transaction."""
        async with self._session_provider.session() as session:
            persisted = await session.get(PromptRecord, record.id)
            if persisted is None:
                session.add(record)
                persisted = record
            else:
                persisted.name = record.name
                persisted.description = record.description
                persisted.latest_version = record.latest_version
                persisted.updated_at = record.updated_at
            if version is not None:
                session.add(version)
            try:
                await session.commit()
            except IntegrityError as error:
                await session.rollback()
                if PROMPT_NAME_CONSTRAINT in str(error.orig):
                    raise PromptNameConflictError(record.name) from error
                raise
        return persisted

    async def find_by_id(self, identifier: UUID) -> PromptRecord | None:
        async with self._session_provider.session() as session:
            return await session.get(PromptRecord, identifier)

    async def find_page(self, query: ListPromptsQuery) -> tuple[list[PromptRecord], int]:
        sort_column = {
            PromptSortBy.NAME: PromptRecord.name,
            PromptSortBy.CREATED_AT: PromptRecord.created_at,
            PromptSortBy.UPDATED_AT: PromptRecord.updated_at,
        }[query.sort_by]
        ordering = sort_column.desc() if query.order is SortOrder.DESC else sort_column.asc()
        statement = select(PromptRecord)
        if query.name is not None:
            statement = statement.where(PromptRecord.name.icontains(query.name, autoescape=True))
        statement = statement.order_by(
            ordering, PromptRecord.created_at.desc(), PromptRecord.id.desc()
        )
        return await read_page(self._session_provider, statement, query.offset, query.limit)

    async def find_version(self, prompt_id: UUID, version: int) -> PromptVersionRecord | None:
        async with self._session_provider.session() as session:
            return await session.get(PromptVersionRecord, (prompt_id, version))

    async def find_versions_page(
        self, query: ListPromptVersionsQuery
    ) -> tuple[list[PromptVersionRecord], int]:
        ordering = (
            PromptVersionRecord.version.desc()
            if query.order is SortOrder.DESC
            else PromptVersionRecord.version.asc()
        )
        statement = (
            select(PromptVersionRecord)
            .where(PromptVersionRecord.prompt_id == query.prompt_id)
            .order_by(ordering)
        )
        return await read_page(self._session_provider, statement, query.offset, query.limit)
