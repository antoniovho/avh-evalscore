from evalscore.domain.model.traces.imported_trace import ImportedTrace
from evalscore.infrastructure.adapters.output.commons.persistence.trace_mapper import (
    trace_from_payload,
    trace_to_payload,
)
from evalscore.infrastructure.adapters.output.traces.persistence.dtos.imported_trace_dto import (
    ImportedTraceRecord,
)


def trace_to_record(trace: ImportedTrace) -> ImportedTraceRecord:
    return ImportedTraceRecord(
        id=trace.identifier,
        trace_id=trace.trace_id,
        session_id=trace.session_id,
        output=trace.output,
        trace=trace_to_payload(trace.trace),
        created_at=trace.created_at,
    )


def trace_from_record(record: ImportedTraceRecord) -> ImportedTrace:
    trace = trace_from_payload(record.trace)
    if trace is None:
        raise ValueError("persisted imported trace is missing its evidence")
    return ImportedTrace(
        record.id, record.trace_id, record.session_id, record.output, trace, record.created_at
    )
