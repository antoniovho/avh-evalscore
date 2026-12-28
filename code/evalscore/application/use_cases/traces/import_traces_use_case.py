from evalscore.application.commands.traces import ImportTracesCommand
from evalscore.application.ports.input.traces.import_traces_port import ImportTracesPort
from evalscore.application.ports.output.persistence.traces.imported_trace_repository_port import (
    ImportedTraceRepositoryPort,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.imported_trace import ImportedTrace


class ImportTracesUseCase(ImportTracesPort):
    def __init__(self, repository: ImportedTraceRepositoryPort) -> None:
        self._repository = repository

    async def execute(self, command: ImportTracesCommand) -> tuple[ImportedTrace, ...]:
        if not 1 <= len(command.traces) <= 100:
            raise ValidationError("ingestion requires between 1 and 100 traces")
        return await self._repository.create_many(command.traces)
