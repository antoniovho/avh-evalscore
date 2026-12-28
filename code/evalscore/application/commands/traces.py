from dataclasses import dataclass
from uuid import UUID

from evalscore.domain.model.traces.imported_trace import ImportedTrace


@dataclass(frozen=True)
class ImportTracesCommand:
    traces: tuple[ImportedTrace, ...]


@dataclass(frozen=True)
class TraceCaseBinding:
    case_id: UUID
    trace_id: UUID


@dataclass(frozen=True)
class ScheduleTraceRunCommand:
    evaluation_id: UUID
    bindings: tuple[TraceCaseBinding, ...]
