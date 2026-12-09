import asyncio
from uuid import uuid4

import httpx

from evalscore.config import ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import (
    DeepEvalMetricKind,
    Evaluation,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase, EvaluationCaseKind
from evalscore.domain.model.traces.evaluation_trace import TraceStepKind
from evalscore.infrastructure.adapters.output.providers.aillm_runtime import (
    target_invoker_adapter as aillm_adapter,
)
from tests.mothers.providers import NOW, _evaluation


class TestAillmRuntimeTargetInvokerAdapter:
    async def test_when_runtime_calls_mcp_tool_expect_complete_agent_trace(
        self, monkeypatch
    ) -> None:
        client = StubRuntimeClient(
            responses=[
                {"tools": [_tool_descriptor()]},
                {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call-1",
                                        "function": {
                                            "name": "get_order",
                                            "arguments": '{"orderId":"ORD-123"}',
                                        },
                                    }
                                ],
                            }
                        }
                    ],
                    "usage": {"prompt_tokens": 50, "completion_tokens": 10, "total_tokens": 60},
                },
                {"data": {"content": [{"type": "text", "text": "dispatched"}]}},
                {"choices": [{"message": {"role": "assistant", "content": "Order dispatched."}}]},
            ]
        )
        monkeypatch.setattr(
            "evalscore.infrastructure.adapters.output.providers.aillm_runtime.target_invoker_adapter.httpx.AsyncClient",
            lambda **_kwargs: client,
        )
        profiles = ProviderProfilesSettings.model_validate(
            {
                "aillm_runtime_profiles": {
                    "runtime": {
                        "api_base": "https://runtime.example",
                        "api_key": "virtual-key",
                    }
                }
            }
        )
        invoker = aillm_adapter.AillmRuntimeTargetInvokerAdapter(profiles)

        result = await invoker.invoke(_aillm_evaluation(), _single_turn_case(), asyncio.Event())

        assert result.output == "Order dispatched."
        assert result.trace is not None
        assert [step.kind for step in result.trace.steps] == [
            TraceStepKind.AGENT,
            TraceStepKind.MODEL,
            TraceStepKind.TOOL,
            TraceStepKind.MODEL,
        ]
        assert [request[0] for request in client.requests] == ["GET", "POST", "POST", "POST"]
        assert all("virtual-key" not in (step.input or "") for step in result.trace.steps)
        steps = result.trace.steps
        assert [(step.step_id, step.parent_id) for step in steps] == [
            ("tools-list", None),
            ("model-1", None),
            ("model-1-tool-1", "model-1"),
            ("model-2", None),
        ]
        assert steps[1].usage is not None and steps[1].usage.total_tokens == 60
        assert [call.name for call in steps[1].tool_calls] == ["get_order"]
        assert steps[3].usage is None and steps[3].tool_calls == ()


def _aillm_evaluation() -> Evaluation:
    evaluation = _evaluation(DeepEvalMetricKind.G_EVAL)
    evaluation.target = TargetConfiguration(
        kind=TargetKind.AILLM_RUNTIME,
        profile="runtime",
        model="gemini-3.5-flash",
    )
    return evaluation


def _single_turn_case() -> EvaluationCase:
    return EvaluationCase(
        identifier=uuid4(),
        evaluation_id=uuid4(),
        kind=EvaluationCaseKind.SINGLE_TURN,
        input="Where is order ORD-123?",
        messages=(),
        expected_output=None,
        created_at=NOW,
        updated_at=NOW,
    )


def _tool_descriptor() -> dict[str, object]:
    return {
        "name": "get_order",
        "description": "Read an order.",
        "inputSchema": {"type": "object", "properties": {"orderId": {"type": "string"}}},
        "mcp_info": {"server_id": "aimcp"},
    }


class StubRuntimeClient:
    def __init__(self, responses: list[dict[str, object]]) -> None:
        self._responses = iter(responses)
        self.requests: list[tuple[str, str, dict[str, object] | None]] = []

    async def __aenter__(self) -> "StubRuntimeClient":
        return self

    async def __aexit__(self, *_args) -> None:
        return None

    async def get(self, url: str, **_kwargs) -> httpx.Response:
        self.requests.append(("GET", url, None))
        return httpx.Response(
            200,
            json=next(self._responses),
            request=httpx.Request("GET", url),
        )

    async def post(self, url: str, *, json: dict[str, object], **_kwargs) -> httpx.Response:
        self.requests.append(("POST", url, json))
        return httpx.Response(
            200,
            json=next(self._responses),
            request=httpx.Request("POST", url),
        )
