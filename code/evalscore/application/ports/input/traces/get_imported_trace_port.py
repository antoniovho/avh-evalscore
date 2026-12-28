from typing import Protocol
from uuid import UUID

from evalscore.domain.model.traces.imported_trace import ImportedTrace


class GetImportedTracePort(Protocol):
    async def execute(self, identifier: UUID) -> ImportedTrace: ...
