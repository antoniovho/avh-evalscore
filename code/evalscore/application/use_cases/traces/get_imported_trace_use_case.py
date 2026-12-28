from uuid import UUID

from evalscore.application.ports.input.traces.get_imported_trace_port import GetImportedTracePort
from evalscore.application.ports.output.persistence.traces.imported_trace_repository_port import (
    ImportedTraceRepositoryPort,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.traces.imported_trace import ImportedTrace


class GetImportedTraceUseCase(GetImportedTracePort):
    def __init__(self, repository: ImportedTraceRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, identifier: UUID) -> ImportedTrace:
        trace = await self._repository.find_by_id(identifier)
        if trace is None:
            raise EntityNotFoundError("imported trace", str(identifier))
        return trace
