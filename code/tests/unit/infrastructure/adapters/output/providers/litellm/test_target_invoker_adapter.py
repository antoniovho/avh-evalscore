import asyncio
import json
from dataclasses import replace

from litellm import ModelResponse
from pytest_mock import MockerFixture

from evalscore.config import ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import TargetConfiguration, TargetKind
from evalscore.domain.model.traces.evaluation_trace import TokenUsage, ToolCall, TraceStepKind
from evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter import (
    LiteLLMTargetInvokerAdapter,
)
from tests.mothers.evaluations import NOW, a_trajectory_case, an_evaluation


class TestLiteLLMTargetInvokerAdapter:
    async def test_when_model_is_invoked_expect_request_and_sanitized_trace(
        self, mocker: MockerFixture
    ) -> None:
        response = mocker.Mock(
            choices=[mocker.Mock(message=mocker.Mock(content="Order dispatched."))]
        )
        response.model_dump.return_value = {
            "choices": [{"message": {"content": "Order dispatched."}}],
            "authorization": "Bearer test-key",
        }
        completion = mocker.patch(
            "evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter.acompletion",
            new_callable=mocker.AsyncMock,
            return_value=response,
        )
        clock = mocker.patch(
            "evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter.datetime"
        )
        clock.now.return_value = NOW
        profiles = ProviderProfilesSettings.model_validate(
            {"litellm_profiles": {"target": {"api_key": "test-key"}}}
        )
        evaluation = replace(
            an_evaluation(),
            target=TargetConfiguration(
                kind=TargetKind.LITELLM, profile="target", model="openai/gpt-4.1-mini"
            ),
        )
        evaluation_case = a_trajectory_case()
        invoker = LiteLLMTargetInvokerAdapter(profiles)

        result = await invoker.invoke(evaluation, evaluation_case, asyncio.Event())

        completion.assert_awaited_once_with(
            model="openai/gpt-4.1-mini",
            messages=[{"role": "user", "content": evaluation_case.input}],
            api_key="test-key",
            api_base=None,
        )
        assert result.output == "Order dispatched."
        assert result.trace is not None
        step = result.trace.steps[0]
        assert step.kind is TraceStepKind.MODEL
        assert step.started_at == NOW
        assert step.finished_at == NOW
        assert step.input is not None
        assert step.output is not None
        assert json.loads(step.input) == {
            "model": "openai/gpt-4.1-mini",
            "messages": [{"role": "user", "content": evaluation_case.input}],
        }
        assert json.loads(step.output) == {
            "choices": [{"message": {"content": "Order dispatched."}}],
            "authorization": "[REDACTED]",
        }

    async def test_when_model_reports_usage_and_tool_calls_expect_enriched_priced_step(
        self, mocker: MockerFixture
    ) -> None:
        response = ModelResponse(
            model="gpt-4.1-mini",
            choices=[
                {
                    "message": {
                        "role": "assistant",
                        "content": "Checking the order.",
                        "tool_calls": [
                            {
                                "id": "call-1",
                                "type": "function",
                                "function": {"name": "get_order", "arguments": '{"id": "1"}'},
                            }
                        ],
                    }
                }
            ],
            usage={"prompt_tokens": 1000, "completion_tokens": 200, "total_tokens": 1200},
        )
        mocker.patch(
            "evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter.acompletion",
            new_callable=mocker.AsyncMock,
            return_value=response,
        )
        profiles = ProviderProfilesSettings.model_validate(
            {"litellm_profiles": {"target": {"api_key": "test-key"}}}
        )
        evaluation = replace(
            an_evaluation(),
            target=TargetConfiguration(
                kind=TargetKind.LITELLM, profile="target", model="gpt-4.1-mini"
            ),
        )

        result = await LiteLLMTargetInvokerAdapter(profiles).invoke(
            evaluation, a_trajectory_case(), asyncio.Event()
        )

        assert result.trace is not None
        step = result.trace.steps[0]
        assert step.step_id == "model-1"
        assert step.usage == TokenUsage(1000, 200, 1200, 0)
        assert step.tool_calls == (ToolCall("get_order", '{"id": "1"}', "call-1"),)
        assert step.cost_usd is not None and step.cost_usd > 0

    async def test_when_profile_uses_a_gateway_expect_proxy_route_and_configured_name_in_trace(
        self, mocker: MockerFixture
    ) -> None:
        response = mocker.Mock(choices=[mocker.Mock(message=mocker.Mock(content="OK"))])
        response.model_dump.return_value = {}
        completion = mocker.patch(
            "evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter.acompletion",
            new_callable=mocker.AsyncMock,
            return_value=response,
        )
        profiles = ProviderProfilesSettings.model_validate(
            {"litellm_profiles": {"gw": {"api_key": "k", "api_base": "http://litellm:4000"}}}
        )
        evaluation = replace(
            an_evaluation(),
            target=TargetConfiguration(kind=TargetKind.LITELLM, profile="gw", model="local-model"),
        )

        result = await LiteLLMTargetInvokerAdapter(profiles).invoke(
            evaluation, a_trajectory_case(), asyncio.Event()
        )

        assert completion.await_args.kwargs["model"] == "litellm_proxy/local-model"
        assert completion.await_args.kwargs["api_base"] == "http://litellm:4000/"
        assert result.trace is not None and result.trace.steps[0].name == "local-model"
