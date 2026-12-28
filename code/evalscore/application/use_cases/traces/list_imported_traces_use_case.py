from evalscore.application.ports.input.traces.list_imported_traces_port import (
    ListImportedTracesPort,
)
from evalscore.application.ports.output.persistence.traces.imported_trace_repository_port import (
    ImportedTraceRepositoryPort,
)
from evalscore.application.queries.traces import ImportedTracePage, ListImportedTracesQuery
from evalscore.domain.model.exceptions.validation_error import ValidationError


class ListImportedTracesUseCase(ListImportedTracesPort):
    def __init__(self, repository: ImportedTraceRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, query: ListImportedTracesQuery) -> ImportedTracePage:
        if query.offset < 0 or not 1 <= query.limit <= 100:
            raise ValidationError("invalid trace pagination")
        return await self._repository.find_page(query)
