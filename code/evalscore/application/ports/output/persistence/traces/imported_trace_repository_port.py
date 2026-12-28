from typing import Protocol
from uuid import UUID

from evalscore.application.queries.traces import ImportedTracePage, ListImportedTracesQuery
from evalscore.domain.model.traces.imported_trace import ImportedTrace


class ImportedTraceRepositoryPort(Protocol):
    async def create_many(self, traces: tuple[ImportedTrace, ...]) -> tuple[ImportedTrace, ...]: ...

    async def find_by_id(self, identifier: UUID) -> ImportedTrace | None: ...

    async def find_page(self, query: ListImportedTracesQuery) -> ImportedTracePage: ...
