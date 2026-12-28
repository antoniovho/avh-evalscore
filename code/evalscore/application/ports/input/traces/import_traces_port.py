from typing import Protocol

from evalscore.application.commands.traces import ImportTracesCommand
from evalscore.domain.model.traces.imported_trace import ImportedTrace


class ImportTracesPort(Protocol):
    async def execute(self, command: ImportTracesCommand) -> tuple[ImportedTrace, ...]: ...
