from evalscore.infrastructure.adapters.input.rest.traces.trace_mapper import TraceRestMapper
from tests.mothers.evaluations import NOW, a_trace


class TestTraceRestMapper:
    def test_when_trace_is_mapped_expect_transport_fields_and_timestamps_preserved(self) -> None:
        trace = a_trace()

        payload = TraceRestMapper.to_trace(trace)

        assert payload == {
            "steps": [
                {
                    "kind": "TOOL",
                    "name": "get_order",
                    "input": '{"orderId": "ORD-123"}',
                    "output": '{"status": "dispatched"}',
                    "startedAt": NOW.isoformat(),
                    "finishedAt": NOW.isoformat(),
                    "metadata": {},
                    "truncated": False,
                }
            ]
        }
