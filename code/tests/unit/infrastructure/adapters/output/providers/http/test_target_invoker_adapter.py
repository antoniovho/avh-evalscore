import asyncio

import httpx
import pytest
from pydantic import SecretStr

from evalscore.config import HttpTargetProfile, ProviderProfilesSettings
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.evaluation_trace import MAX_TRACE_STEPS, TraceStepKind
from evalscore.infrastructure.adapters.output.providers.http.target_invoker_adapter import (
    HttpTargetInvokerAdapter,
    _invocation_from_http_envelope,
)
from tests.mothers.evaluations import a_trajectory_case, an_evaluation
from tests.mothers.providers import NOW


class TestHttpTraceEnvelope:
    async def test_when_target_returns_valid_envelope_expect_normalized_invocation(
        self, monkeypatch
    ) -> None:
        client = _HttpClient(
            httpx.Response(
                200,
                json={"output": "Order dispatched.", "trace": None},
                request=httpx.Request("POST", "https://runtime.example/invoke"),
            )
        )
        monkeypatch.setattr(
            "evalscore.infrastructure.adapters.output.providers.http.target_invoker_adapter.httpx.AsyncClient",
            lambda **_kwargs: client,
        )
        adapter = HttpTargetInvokerAdapter(_profiles())
        evaluation_case = a_trajectory_case()

        invocation = await adapter.invoke(an_evaluation(), evaluation_case, asyncio.Event())

        assert invocation.output == "Order dispatched."
        assert invocation.trace is None
        assert client.request == (
            "https://runtime.example/invoke",
            {
                "kind": "TRAJECTORY",
                "input": "Where is my order?",
                "messages": [],
                "expectedOutput": "Order ORD-123 is dispatched.",
            },
            {"Authorization": "Bearer target-key"},
        )

    async def test_when_invocation_is_already_cancelled_expect_cancellation(self) -> None:
        cancellation = asyncio.Event()
        cancellation.set()

        with pytest.raises(asyncio.CancelledError):
            await HttpTargetInvokerAdapter(_profiles()).invoke(
                an_evaluation(), a_trajectory_case(), cancellation
            )

    async def test_when_target_profile_is_missing_expect_configuration_error(self) -> None:
        with pytest.raises(RuntimeError, match="not configured"):
            await HttpTargetInvokerAdapter(ProviderProfilesSettings()).invoke(
                an_evaluation(), a_trajectory_case(), asyncio.Event()
            )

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
        envelope = {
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

        with pytest.raises(RuntimeError, match="metadata"):
            _invocation_from_http_envelope(envelope)

    def test_when_runtime_trace_exceeds_step_limit_expect_validation_error(self) -> None:
        step = {"kind": "TOOL", "startedAt": NOW.isoformat(), "finishedAt": NOW.isoformat()}
        envelope = {"output": "ok", "trace": {"steps": [step] * (MAX_TRACE_STEPS + 1)}}

        with pytest.raises(ValidationError, match="cannot exceed 1000 steps"):
            _invocation_from_http_envelope(envelope)

    def test_when_runtime_step_is_long_expect_complete_content_kept(self) -> None:
        step = {
            "kind": "TOOL",
            "input": "i" * 60_000,
            "startedAt": NOW.isoformat(),
            "finishedAt": NOW.isoformat(),
        }

        invocation = _invocation_from_http_envelope({"output": "ok", "trace": {"steps": [step]}})

        assert invocation.trace is not None
        assert invocation.trace.steps[0].input == "i" * 60_000

    @pytest.mark.parametrize(
        ("envelope", "message"),
        [
            ([], "invalid response envelope"),
            ({"output": ""}, "non-empty output"),
            ({"output": "ok", "trace": {}}, "steps array"),
        ],
    )
    def test_when_runtime_envelope_is_invalid_expect_error(self, envelope, message: str) -> None:
        with pytest.raises(RuntimeError, match=message):
            _invocation_from_http_envelope(envelope)


class _HttpClient:
    def __init__(self, response: httpx.Response) -> None:
        self._response = response
        self.request: tuple[str, dict[str, object], dict[str, str]] | None = None

    async def __aenter__(self) -> "_HttpClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def post(
        self, url: str, *, json: dict[str, object], headers: dict[str, str]
    ) -> httpx.Response:
        self.request = (url, json, headers)
        return self._response


def _profiles() -> ProviderProfilesSettings:
    return ProviderProfilesSettings(
        http_target_profiles={
            "runtime": HttpTargetProfile(
                endpoint="https://runtime.example/invoke",
                authorization=SecretStr("Bearer target-key"),
            )
        }
    )
