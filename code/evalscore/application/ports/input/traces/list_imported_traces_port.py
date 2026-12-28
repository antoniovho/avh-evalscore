from typing import Protocol

from evalscore.application.queries.traces import ImportedTracePage, ListImportedTracesQuery


class ListImportedTracesPort(Protocol):
    async def execute(self, query: ListImportedTracesQuery) -> ImportedTracePage: ...
