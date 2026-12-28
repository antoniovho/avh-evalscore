from dataclasses import dataclass

from evalscore.domain.model.traces.imported_trace import ImportedTrace


@dataclass(frozen=True)
class ListImportedTracesQuery:
    offset: int = 0
    limit: int = 20
    trace_id: str | None = None
    session_id: str | None = None


@dataclass(frozen=True)
class ImportedTracePage:
    data: tuple[ImportedTrace, ...]
    offset: int
    limit: int
    total: int
