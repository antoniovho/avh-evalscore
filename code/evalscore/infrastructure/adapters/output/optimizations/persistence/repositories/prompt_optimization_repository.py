"""Transactional job claims and atomic publication with fencing against stale workers."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, or_, select

from evalscore.application.queries.optimizations import ListPromptOptimizationsQuery
from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.optimizations.prompt_optimization import OPTIMIZATION_LEASE
from evalscore.infrastructure.adapters.output.commons.persistence.pagination import read_page
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.optimizations.persistence.dtos.prompt_optimization_dto import (  # noqa: E501
    PromptOptimizationRecord,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.dtos.prompt_dto import (
    PromptRecord,
    PromptVersionRecord,
)


class PromptOptimizationRepository:
    def __init__(self, sessions: PostgresSessionProvider) -> None:
        self._sessions = sessions

    async def create(self, record: PromptOptimizationRecord) -> PromptOptimizationRecord:
        async with self._sessions.session() as session, session.begin():
            session.add(record)
            await session.flush()
            return record

    async def find_by_id(self, identifier: UUID) -> PromptOptimizationRecord | None:
        async with self._sessions.session() as session:
            return await session.get(PromptOptimizationRecord, identifier)

    async def find_page(
        self, query: ListPromptOptimizationsQuery
    ) -> tuple[list[PromptOptimizationRecord], int]:
        model = PromptOptimizationRecord
        statement = select(model)
        if query.evaluation_id is not None:
            statement = statement.where(model.evaluation_id == query.evaluation_id)
        columns = (model.created_at, model.id)
        statement = statement.order_by(
            *(c.desc() if query.order is SortOrder.DESC else c.asc() for c in columns)
        )
        return await read_page(self._sessions, statement, query.offset, query.limit)

    async def claim_next(self, now: datetime) -> PromptOptimizationRecord | None:
        model = PromptOptimizationRecord
        statement = (
            select(model)
            .where(
                or_(
                    model.status == "PENDING",
                    and_(model.status == "RUNNING", model.updated_at <= now - OPTIMIZATION_LEASE),
                )
            )
            .order_by(model.created_at, model.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        async with self._sessions.session() as session, session.begin():
            record = await session.scalar(statement)
            if record is None:
                return None
            record.status, record.updated_at = "RUNNING", now
            await session.flush()
            return record

    async def finish(
        self,
        record: PromptOptimizationRecord,
        claimed_at: datetime,
        prompt: PromptRecord | None,
        versions: tuple[PromptVersionRecord, ...],
    ) -> PromptOptimizationRecord | None:
        async with self._sessions.session() as session, session.begin():
            stored = await session.get(PromptOptimizationRecord, record.id, with_for_update=True)
            if stored is None:
                return None
            if stored.status != "RUNNING" or stored.updated_at != claimed_at:
                return stored
            if prompt is not None:
                session.add(prompt)
                await session.flush()
                session.add_all(versions)
            stored.status, stored.error = record.status, record.error
            stored.candidates, stored.updated_at = record.candidates, record.updated_at
            await session.flush()
            return stored
