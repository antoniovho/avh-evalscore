import json

import pytest
from avh_evalscore_server.models.import_traces_request import ImportTracesRequest

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.infrastructure.adapters.input.rest.traces.imported_trace_mapper import (
    ImportedTraceRestMapper,
)
from tests.mothers.evaluations import NOW
from tests.mothers.imported_traces import a_logging_event, an_imported_trace


def parse(events):
    return ImportedTraceRestMapper.to_command(
        ImportTracesRequest.model_validate(events).to_dict(), NOW
    ).traces


def test_actual_generic_api_batch_groups_orders_and_deduplicates_content():
    first = a_logging_event()
    second = a_logging_event(
        id="call-2",
        startTime=NOW.timestamp() + 2,
        endTime=NOW.timestamp() + 3,
        response=json.dumps({"choices": [{"message": {"content": "final"}}]}),
    )
    third = a_logging_event(id="call-3", trace_id="other")
    traces = parse([second, first, third])
    assert len(traces) == 2
    assert traces[0].output == "final"
    assert [s.step_id for s in traces[0].trace.steps] == ["call-1", "call-2"]
    assert traces[0].trace.usage_totals().total_tokens == 10
    assert traces[0].identifier == parse([first, second])[0].identifier
    assert traces[0].trace.steps[0].metadata == {}


def test_normalized_roundtrip_and_retry():
    trace = an_imported_trace()
    payload = ImportedTraceRestMapper.to_trace(trace)
    payload.pop("id")
    payload.pop("createdAt")
    assert parse(payload)[0] == trace


def test_normalized_failed_trace_without_session_roundtrips():
    trace = parse([a_logging_event(session_id=None, status="failure", response=None)])[0]
    payload = ImportedTraceRestMapper.to_trace(trace)
    payload.pop("id")
    payload.pop("createdAt")
    assert payload["output"] == ""
    assert payload["sessionId"] is None
    assert parse(payload)[0] == trace


@pytest.mark.parametrize(
    "changes",
    [
        {"endTime": 0},
        {"startTime": float("inf")},
        {"response": "not-json"},
        {"response": {"choices": []}},
        {"response": []},
        {"response": {"choices": ["malformed"]}},
        {"response": {"choices": [{"message": "malformed"}]}},
    ],
)
def test_malformed_provider_data_is_rejected(changes):
    with pytest.raises(ValidationError):
        ImportedTraceRestMapper.to_command([a_logging_event(**changes)], NOW)


def test_duplicate_ids_rejected_atomically():
    with pytest.raises(ValidationError):
        parse([a_logging_event(), a_logging_event()])


def test_failed_event_and_fallback_session_grouping():
    trace = parse(
        [a_logging_event(trace_id=None, status="failure", response=None, error_str="failure")]
    )[0]
    assert trace.trace_id == "session-1"
    assert trace.trace.steps[0].status.value == "ERROR"
    assert trace.trace.steps[0].error == "failure"


def test_tools_and_json_encoded_messages_preserved():
    trace = parse(
        [
            a_logging_event(
                messages='[{"role":"user","content":"hi"}]',
                response={
                    "choices": [
                        {
                            "message": {
                                "content": "done",
                                "tool_calls": [
                                    {
                                        "id": "tool-1",
                                        "function": {"name": "lookup", "arguments": '{"key":1}'},
                                    }
                                ],
                            }
                        }
                    ]
                },
                completionStartTime=NOW.timestamp() + 0.1,
            )
        ]
    )[0]
    assert trace.trace.steps[0].tool_calls[0].name == "lookup"
    assert trace.trace.steps[0].ttft_ms == 100


def test_identity_changes_with_evidence():
    assert (
        parse([a_logging_event()])[0].identifier
        != parse([a_logging_event(response_cost=1)])[0].identifier
    )


@pytest.mark.parametrize("count", [0, 101])
def test_batch_size_is_bounded(count):
    with pytest.raises(ValidationError):
        ImportedTraceRestMapper.to_command([a_logging_event()] * count, NOW)


def test_final_tool_only_step_does_not_reuse_intermediate_answer():
    final = a_logging_event(
        id="tool-step",
        startTime=NOW.timestamp() + 2,
        endTime=NOW.timestamp() + 3,
        response={
            "choices": [
                {
                    "message": {
                        "content": None,
                        "tool_calls": [{"function": {"name": "lookup", "arguments": "{}"}}],
                    }
                }
            ]
        },
    )
    trace = parse([a_logging_event(), final])[0]
    assert trace.output == ""
    assert trace.trace.steps[0].output == "hello"
    assert trace.trace.steps[-1].tool_calls[0].name == "lookup"
