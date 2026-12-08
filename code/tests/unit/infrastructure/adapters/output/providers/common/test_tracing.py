import json

from evalscore.infrastructure.adapters.output.providers.common.tracing import _trace_json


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
