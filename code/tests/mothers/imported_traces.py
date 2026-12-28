from evalscore.infrastructure.adapters.input.rest.traces.imported_trace_mapper import (
    ImportedTraceRestMapper,
)
from tests.mothers.evaluations import NOW


def a_logging_event(**changes):
    return {
        "id": "call-1",
        "trace_id": "trace-1",
        "session_id": "session-1",
        "startTime": NOW.timestamp(),
        "endTime": NOW.timestamp() + 1,
        "status": "success",
        "model": "model",
        "response_cost": 0.02,
        "prompt_tokens": 3,
        "completion_tokens": 2,
        "total_tokens": 5,
        "messages": [{"role": "user", "content": "hello"}],
        "response": {"choices": [{"message": {"content": "hello"}}]},
        **changes,
    }


def an_imported_trace():
    return ImportedTraceRestMapper.to_command([a_logging_event()], NOW).traces[0]
