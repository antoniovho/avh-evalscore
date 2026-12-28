from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from evalscore.application.queries.traces import ListImportedTracesQuery
from evalscore.infrastructure.adapters.output.commons.persistence.pagination import read_page
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.traces.persistence.dtos.imported_trace_dto import (
    ImportedTraceRecord,
)


class ImportedTraceRepository:
    def __init__(self, sessions: PostgresSessionProvider) -> None:
        self._sessions = sessions

    async def create_many(self, records: list[ImportedTraceRecord]) -> list[ImportedTraceRecord]:
        result = []
        async with self._sessions.session() as session, session.begin():
            # Consistent locking order prevents deadlocks for overlapping retry batches.
            for record in sorted(records, key=lambda item: item.id):
                await session.execute(
                    insert(ImportedTraceRecord)
                    .values(
                        id=record.id,
                        trace_id=record.trace_id,
                        session_id=record.session_id,
                        output=record.output,
                        trace=record.trace,
                        created_at=record.created_at,
                    )
                    .on_conflict_do_nothing(index_elements=["id"])
                )
                stored = await session.execute(
                    select(ImportedTraceRecord).where(ImportedTraceRecord.id == record.id)
                )
                result.append(stored.scalar_one())
        by_id = {item.id: item for item in result}
        return [by_id[record.id] for record in records]

    async def find_by_id(self, identifier: UUID) -> ImportedTraceRecord | None:
        async with self._sessions.session() as session:
            return await session.get(ImportedTraceRecord, identifier)

    async def find_page(
        self, query: ListImportedTracesQuery
    ) -> tuple[list[ImportedTraceRecord], int]:
        model = ImportedTraceRecord
        statement = select(model)
        if query.trace_id is not None:
            statement = statement.where(model.trace_id == query.trace_id)
        if query.session_id is not None:
            statement = statement.where(model.session_id == query.session_id)
        statement = statement.order_by(model.created_at.desc(), model.id.desc())
        return await read_page(self._sessions, statement, query.offset, query.limit)
