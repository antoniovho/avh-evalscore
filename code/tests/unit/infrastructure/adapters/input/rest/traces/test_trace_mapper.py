from evalscore.domain.model.traces.evaluation_trace import UsageTotals
from evalscore.infrastructure.adapters.input.rest.traces.trace_mapper import TraceRestMapper
from tests.mothers.evaluations import NOW, a_trace, an_enriched_trace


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
                    "id": None,
                    "parentId": None,
                    "status": "OK",
                    "error": None,
                    "costUsd": None,
                    "ttftMs": None,
                }
            ]
        }

    def test_when_enriched_trace_is_mapped_expect_hierarchy_usage_cost_and_tool_calls(
        self,
    ) -> None:
        trace = an_enriched_trace()

        model, tool = TraceRestMapper.to_trace(trace)["steps"]

        assert (model["id"], model["status"], model["costUsd"], model["ttftMs"]) == (
            "model-1",
            "OK",
            0.0004,
            150,
        )
        assert model["usage"] == {
            "promptTokens": 100,
            "completionTokens": 20,
            "totalTokens": 120,
            "cachedTokens": 5,
        }
        assert model["toolCalls"] == [
            {"id": "call-1", "name": "get_order", "arguments": '{"id": "1"}'}
        ]
        assert (tool["parentId"], tool["status"], tool["error"]) == (
            "model-1",
            "ERROR",
            "order service timed out",
        )
        assert "usage" not in tool and "toolCalls" not in tool

    def test_when_usage_totals_are_mapped_expect_contract_field_names(self) -> None:
        totals = UsageTotals(model_calls=2, prompt_tokens=10, total_tokens=12, cost_usd=0.1)

        payload = TraceRestMapper.to_usage_totals(totals)

        assert payload == {
            "modelCalls": 2,
            "promptTokens": 10,
            "completionTokens": 0,
            "totalTokens": 12,
            "cachedTokens": 0,
            "costUsd": 0.1,
        }
