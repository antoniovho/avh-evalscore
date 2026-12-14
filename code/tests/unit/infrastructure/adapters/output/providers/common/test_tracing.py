import json
from types import SimpleNamespace

import pytest

from evalscore.domain.model.traces.evaluation_trace import TokenUsage, ToolCall
from evalscore.infrastructure.adapters.output.providers.common.tracing import (
    _cost_from_header,
    _tool_calls_from_message,
    _trace_json,
    _usage_from_response,
)


class TestTraceJson:
    def test_when_payload_is_large_expect_complete_serialization(self) -> None:
        payload = {"messages": [{"role": "user", "content": "x" * 60_000}]}

        encoded = _trace_json(payload)

        assert json.loads(encoded) == payload

    def test_when_payload_contains_credentials_expect_redacted_nested_values(self) -> None:
        payload = {"api_key": "secret", "request": {"Authorization": "Bearer t", "items": [1]}}

        encoded = _trace_json(payload)

        assert json.loads(encoded) == {
            "api_key": "[REDACTED]",
            "request": {"Authorization": "[REDACTED]", "items": [1]},
        }


class TestUsageFromResponse:
    @pytest.mark.parametrize(
        "response",
        [
            {
                "usage": {
                    "prompt_tokens": 10,
                    "completion_tokens": 4,
                    "total_tokens": 14,
                    "prompt_tokens_details": {"cached_tokens": 3},
                }
            },
            SimpleNamespace(
                usage=SimpleNamespace(
                    prompt_tokens=10,
                    completion_tokens=4,
                    total_tokens=14,
                    prompt_tokens_details=SimpleNamespace(cached_tokens=3),
                )
            ),
        ],
        ids=["mapping", "object"],
    )
    def test_when_response_reports_usage_expect_token_usage(self, response: object) -> None:
        usage = _usage_from_response(response)

        assert usage == TokenUsage(10, 4, 14, 3)

    def test_when_total_is_missing_expect_sum_of_prompt_and_completion(self) -> None:
        usage = _usage_from_response({"usage": {"prompt_tokens": 7, "completion_tokens": "x"}})

        assert usage == TokenUsage(7, 0, 7, 0)

    def test_when_response_has_no_usage_expect_none(self) -> None:
        usage = _usage_from_response({"choices": []})

        assert usage is None


class TestToolCallsFromMessage:
    def test_when_message_requests_tools_expect_valid_calls_only(self) -> None:
        message = {
            "tool_calls": [
                {"id": "call-1", "function": {"name": "get_order", "arguments": '{"id": 1}'}},
                {"id": "", "function": {"name": "search", "arguments": None}},
                {"id": "call-3", "function": {"name": " "}},
                "invalid",
            ]
        }

        calls = _tool_calls_from_message(message)

        assert calls == (
            ToolCall(name="get_order", arguments='{"id": 1}', call_id="call-1"),
            ToolCall(name="search"),
        )

    def test_when_message_has_no_tool_calls_expect_empty(self) -> None:
        calls = _tool_calls_from_message(SimpleNamespace(tool_calls=None))

        assert calls == ()


class TestCostFromHeader:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [(None, None), ("0.0021", 0.0021), ("not-a-number", None), ("-1", None)],
        ids=["missing", "valid", "invalid", "negative"],
    )
    def test_when_header_is_parsed_expect_non_negative_cost_or_none(
        self, value: str | None, expected: float | None
    ) -> None:
        cost = _cost_from_header(value)

        assert cost == expected
