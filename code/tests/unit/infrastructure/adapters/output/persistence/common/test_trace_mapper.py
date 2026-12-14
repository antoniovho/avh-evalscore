from evalscore.domain.model.traces.evaluation_trace import TraceStepStatus
from evalscore.infrastructure.adapters.output.commons.persistence.trace_mapper import (
    trace_from_payload,
    trace_to_payload,
)
from tests.mothers.evaluations import NOW, a_trace, an_enriched_trace


class TestTraceMapper:
    def test_when_enriched_trace_is_stored_expect_lossless_round_trip(self) -> None:
        trace = an_enriched_trace()

        payload = trace_to_payload(trace)

        assert payload is not None
        assert payload["steps"][0]["usage"] == {
            "prompt_tokens": 100,
            "completion_tokens": 20,
            "total_tokens": 120,
            "cached_tokens": 5,
        }
        assert trace_from_payload(payload) == trace

    def test_when_step_was_stored_before_enrichment_expect_defaults(self) -> None:
        payload = {
            "steps": [
                {
                    "kind": "TOOL",
                    "name": "get_order",
                    "input": None,
                    "output": None,
                    "started_at": NOW.isoformat(),
                    "finished_at": NOW.isoformat(),
                    "metadata": {},
                }
            ]
        }

        trace = trace_from_payload(payload)

        assert trace is not None
        step = trace.steps[0]
        assert (step.status, step.usage, step.cost_usd, step.tool_calls) == (
            TraceStepStatus.OK,
            None,
            None,
            (),
        )
        assert trace_from_payload(trace_to_payload(a_trace())) == a_trace()
