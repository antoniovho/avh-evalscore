import pytest

from evalscore.domain.model.traces.evaluation_trace import TraceStepKind
from evalscore.infrastructure.adapters.output.providers.http.target_invoker_adapter import (
    _invocation_from_http_envelope,
)
from tests.mothers.providers import NOW


class TestHttpTraceEnvelope:
    def test_when_runtime_returns_tool_trace_expect_normalized_invocation(self) -> None:
        invocation = _invocation_from_http_envelope(
            {
                "output": "Order dispatched.",
                "trace": {
                    "steps": [
                        {
                            "kind": "TOOL",
                            "name": "get_order",
                            "input": '{"orderId": "ORD-123"}',
                            "output": '{"status": "dispatched"}',
                            "startedAt": NOW.isoformat(),
                            "finishedAt": NOW.isoformat(),
                            "metadata": {"source": "runtime"},
                        }
                    ]
                },
            }
        )

        assert invocation.output == "Order dispatched."
        assert invocation.trace is not None
        assert invocation.trace.steps[0].kind is TraceStepKind.TOOL
        assert invocation.trace.steps[0].name == "get_order"

    def test_when_runtime_trace_metadata_is_not_a_string_map_expect_error(self) -> None:
        with pytest.raises(RuntimeError, match="metadata"):
            _invocation_from_http_envelope(
                {
                    "output": "Order dispatched.",
                    "trace": {
                        "steps": [
                            {
                                "kind": "TOOL",
                                "input": None,
                                "output": None,
                                "startedAt": NOW.isoformat(),
                                "finishedAt": NOW.isoformat(),
                                "metadata": {"retry": 1},
                            }
                        ]
                    },
                }
            )
