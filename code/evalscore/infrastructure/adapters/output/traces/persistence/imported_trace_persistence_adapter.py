from uuid import UUID

from evalscore.application.ports.output.persistence.traces.imported_trace_repository_port import (
    ImportedTraceRepositoryPort,
)
from evalscore.application.queries.traces import ImportedTracePage, ListImportedTracesQuery
from evalscore.domain.model.traces.imported_trace import ImportedTrace
from evalscore.infrastructure.adapters.output.traces.persistence.mappers.imported_trace_persistence_mapper import (  # noqa: E501
    trace_from_record,
    trace_to_record,
)
from evalscore.infrastructure.adapters.output.traces.persistence.repositories.imported_trace_repository import (  # noqa: E501
    ImportedTraceRepository,
)


class ImportedTracePersistenceAdapter(ImportedTraceRepositoryPort):
    def __init__(self, repository: ImportedTraceRepository) -> None:
        self._repository = repository

    async def create_many(self, traces: tuple[ImportedTrace, ...]) -> tuple[ImportedTrace, ...]:
        records = await self._repository.create_many([trace_to_record(trace) for trace in traces])
        return tuple(trace_from_record(record) for record in records)

    async def find_by_id(self, identifier: UUID) -> ImportedTrace | None:
        record = await self._repository.find_by_id(identifier)
        return trace_from_record(record) if record is not None else None

    async def find_page(self, query: ListImportedTracesQuery) -> ImportedTracePage:
        records, total = await self._repository.find_page(query)
        return ImportedTracePage(
            tuple(trace_from_record(r) for r in records), query.offset, query.limit, total
        )
