import asyncio
import json
from dataclasses import replace

import pytest
from litellm import ModelResponse
from pytest_mock import MockerFixture

from evalscore.config import ProviderProfilesSettings
from evalscore.domain.model.evaluations.agent_toolset import (
    AgentToolset,
    SimulatedTool,
    SimulatedToolResponse,
)
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCaseDetails
from evalscore.domain.model.exceptions.target_invocation_error import TargetInvocationError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_reference import PromptSnapshot, PromptSource
from evalscore.domain.model.traces.evaluation_trace import (
    TokenUsage,
    ToolCall,
    TraceStepKind,
    TraceStepStatus,
)
from evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter import (
    LiteLLMTargetInvokerAdapter,
)
from tests.mothers.evaluations import NOW, a_trajectory_case, an_agent_target, an_evaluation
from tests.mothers.prompts import PROMPT_ID, a_local_prompt_snapshot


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


ACOMPLETION = (
    "evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter.acompletion"
)
GATEWAY_PROFILES = ProviderProfilesSettings.model_validate(
    {"litellm_profiles": {"gw": {"api_key": "k", "api_base": "http://litellm:4000"}}}
)


def _a_reply(content: str | None, *calls: tuple[str, str, str]) -> ModelResponse:
    message: dict[str, object] = {"role": "assistant", "content": content}
    if calls:
        message["tool_calls"] = [
            {"id": call_id, "type": "function", "function": {"name": name, "arguments": args}}
            for call_id, name, args in calls
        ]
    return ModelResponse(model="gpt-4.1-mini", choices=[{"message": message}])


def _an_agent_evaluation(**target_overrides: object) -> Evaluation:
    return replace(an_evaluation(), target=replace(an_agent_target(), **target_overrides))


class TestLiteLLMAgentTargets:
    async def test_when_agent_calls_a_tool_expect_simulated_answer_and_agent_trace(
        self, mocker: MockerFixture
    ) -> None:
        completion = mocker.patch(
            ACOMPLETION,
            new_callable=mocker.AsyncMock,
            side_effect=[
                _a_reply(None, ("call-a", "get_order", '{"orderId": "A-1"}')),
                _a_reply("Order A-1 has shipped."),
            ],
        )
        evaluation_case = a_trajectory_case()

        result = await LiteLLMTargetInvokerAdapter(GATEWAY_PROFILES).invoke(
            _an_agent_evaluation(), evaluation_case, asyncio.Event()
        )

        assert result.output == "Order A-1 has shipped."
        assert result.trace is not None
        assert [(step.step_id, step.kind, step.parent_id) for step in result.trace.steps] == [
            ("agent", TraceStepKind.AGENT, None),
            ("model-1", TraceStepKind.MODEL, "agent"),
            ("tool-1", TraceStepKind.TOOL, "agent"),
            ("model-2", TraceStepKind.MODEL, "agent"),
        ]
        root, _, tool, _ = result.trace.steps
        assert (root.status, root.output) == (TraceStepStatus.OK, "Order A-1 has shipped.")
        assert (tool.name, tool.input, tool.output) == (
            "get_order",
            '{"orderId": "A-1"}',
            '{"status":"SHIPPED"}',
        )
        first, second = completion.await_args_list
        assert first.kwargs["tools"] == [
            {
                "type": "function",
                "function": {
                    "name": "get_order",
                    "description": "Returns the status of an order.",
                    "parameters": {
                        "type": "object",
                        "properties": {"orderId": {"type": "string"}},
                        "required": ["orderId"],
                    },
                },
            }
        ]
        assert (first.kwargs["temperature"], first.kwargs["max_tokens"]) == (0, 256)
        assert (first.kwargs["top_p"], first.kwargs["seed"]) == (1, 42)
        assert second.kwargs["messages"][1:] == [
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call-a",
                        "type": "function",
                        "function": {"name": "get_order", "arguments": '{"orderId": "A-1"}'},
                    }
                ],
            },
            {"role": "tool", "tool_call_id": "call-a", "content": '{"status":"SHIPPED"}'},
        ]

    async def test_when_arguments_match_no_response_expect_default_output(
        self, mocker: MockerFixture
    ) -> None:
        mocker.patch(
            ACOMPLETION,
            new_callable=mocker.AsyncMock,
            side_effect=[
                _a_reply(None, ("call-a", "get_order", '{"orderId": "Z-9"}')),
                _a_reply("I could not find that order."),
            ],
        )

        result = await LiteLLMTargetInvokerAdapter(GATEWAY_PROFILES).invoke(
            _an_agent_evaluation(), a_trajectory_case(), asyncio.Event()
        )

        assert result.trace is not None
        tool = result.trace.steps[2]
        assert (tool.output, tool.status) == ('{"error":"order not found"}', TraceStepStatus.OK)

    async def test_when_tool_call_cannot_be_simulated_expect_error_steps_fed_back(
        self, mocker: MockerFixture
    ) -> None:
        strict_tool = SimulatedTool(
            name="get_order",
            responses=(SimulatedToolResponse(arguments={"orderId": "A-1"}, output="SHIPPED"),),
        )
        completion = mocker.patch(
            ACOMPLETION,
            new_callable=mocker.AsyncMock,
            side_effect=[
                _a_reply(
                    None,
                    ("", "cancel_order", "{}"),
                    ("call-b", "get_order", "not json"),
                    ("call-c", "get_order", "[1]"),
                    ("call-d", "get_order", '{"orderId": "Z-9"}'),
                ),
                _a_reply("Sorry, I cannot help."),
            ],
        )
        evaluation = _an_agent_evaluation(toolset=AgentToolset(tools=(strict_tool,)))

        result = await LiteLLMTargetInvokerAdapter(GATEWAY_PROFILES).invoke(
            evaluation, a_trajectory_case(), asyncio.Event()
        )

        assert result.trace is not None
        tools = [step for step in result.trace.steps if step.kind is TraceStepKind.TOOL]
        assert {step.status for step in tools} == {TraceStepStatus.ERROR}
        assert [step.error for step in tools] == [
            "unknown tool 'cancel_order'",
            "tool 'get_order' received invalid JSON arguments",
            "tool 'get_order' arguments must be a JSON object",
            "no simulated response of tool 'get_order' matches the arguments",
        ]
        fed_back = completion.await_args_list[1].kwargs["messages"][2:]
        assert fed_back[0] == {
            "role": "tool",
            "tool_call_id": "call-1",
            "content": json.dumps({"error": "unknown tool 'cancel_order'"}),
        }
        assert [message["tool_call_id"] for message in fed_back] == [
            "call-1",
            "call-b",
            "call-c",
            "call-d",
        ]

    async def test_when_agent_reaches_turn_limit_expect_error_with_partial_trace(
        self, mocker: MockerFixture
    ) -> None:
        mocker.patch(
            ACOMPLETION,
            new_callable=mocker.AsyncMock,
            side_effect=[
                _a_reply(None, (f"call-{turn}", "get_order", '{"orderId": "A-1"}'))
                for turn in range(2)
            ],
        )

        with pytest.raises(TargetInvocationError) as raised:
            await LiteLLMTargetInvokerAdapter(GATEWAY_PROFILES).invoke(
                _an_agent_evaluation(max_agent_turns=2), a_trajectory_case(), asyncio.Event()
            )

        assert str(raised.value) == "agent reached maxAgentTurns (2) with pending tool calls"
        trace = raised.value.trace
        assert trace is not None
        assert [step.step_id for step in trace.steps] == [
            "agent",
            "model-1",
            "tool-1",
            "model-2",
            "tool-2",
        ]
        assert (trace.steps[0].status, trace.steps[0].output) == (TraceStepStatus.ERROR, None)

    async def test_when_agent_answers_empty_expect_error_with_partial_trace(
        self, mocker: MockerFixture
    ) -> None:
        mocker.patch(ACOMPLETION, new_callable=mocker.AsyncMock, return_value=_a_reply("  "))

        with pytest.raises(TargetInvocationError) as raised:
            await LiteLLMTargetInvokerAdapter(GATEWAY_PROFILES).invoke(
                _an_agent_evaluation(), a_trajectory_case(), asyncio.Event()
            )

        assert raised.value.trace is not None
        assert [step.step_id for step in raised.value.trace.steps] == ["agent", "model-1"]

    async def test_when_run_is_cancelled_between_turns_expect_cancelled_error(
        self, mocker: MockerFixture
    ) -> None:
        cancellation = asyncio.Event()

        async def reply_and_cancel(**_: object) -> ModelResponse:
            cancellation.set()
            return _a_reply(None, ("call-a", "get_order", '{"orderId": "A-1"}'))

        completion = mocker.patch(ACOMPLETION, side_effect=reply_and_cancel)

        with pytest.raises(asyncio.CancelledError):
            await LiteLLMTargetInvokerAdapter(GATEWAY_PROFILES).invoke(
                _an_agent_evaluation(), a_trajectory_case(), cancellation
            )

        assert completion.call_count == 1


class TestLiteLLMPromptTargets:
    async def test_when_local_prompt_is_pinned_expect_rendered_messages_before_case(
        self, mocker: MockerFixture
    ) -> None:
        completion = mocker.patch(
            ACOMPLETION, new_callable=mocker.AsyncMock, return_value=_a_reply("Done.")
        )
        evaluation_case = _a_case_with_variables()

        result = await LiteLLMTargetInvokerAdapter(GATEWAY_PROFILES).invoke(
            _a_plain_evaluation(),
            evaluation_case,
            asyncio.Event(),
            prompt=a_local_prompt_snapshot(),
        )

        request = completion.await_args.kwargs
        assert request["messages"] == [
            {"role": "system", "content": "You help Ana with billing."},
            {"role": "user", "content": evaluation_case.input},
        ]
        assert "extra_body" not in request
        assert result.trace.steps[0].metadata == {
            "target_kind": "LITELLM",
            "profile": "gw",
            "prompt_source": "LOCAL",
            "prompt_id": str(PROMPT_ID),
            "prompt_version": "1",
        }

    async def test_when_litellm_prompt_is_pinned_expect_gateway_prompt_fields(
        self, mocker: MockerFixture
    ) -> None:
        completion = mocker.patch(
            ACOMPLETION, new_callable=mocker.AsyncMock, return_value=_a_reply("Done.")
        )
        evaluation_case = _a_case_with_variables()
        snapshot = PromptSnapshot(PromptSource.LITELLM, "support-agent", 3, NOW)

        await LiteLLMTargetInvokerAdapter(GATEWAY_PROFILES).invoke(
            _a_plain_evaluation(), evaluation_case, asyncio.Event(), prompt=snapshot
        )

        request = completion.await_args.kwargs
        assert request["messages"] == [{"role": "user", "content": evaluation_case.input}]
        assert request["extra_body"] == {
            "prompt_id": "support-agent",
            "prompt_version": 3,
            "prompt_variables": {"customerName": "Ana", "topic": "billing"},
        }

    async def test_when_local_prompt_variable_is_missing_expect_no_model_call(
        self, mocker: MockerFixture
    ) -> None:
        completion = mocker.patch(ACOMPLETION, new_callable=mocker.AsyncMock)

        with pytest.raises(ValidationError, match="prompt variables are missing"):
            await LiteLLMTargetInvokerAdapter(GATEWAY_PROFILES).invoke(
                _a_plain_evaluation(),
                a_trajectory_case(),
                asyncio.Event(),
                prompt=a_local_prompt_snapshot(),
            )

        completion.assert_not_awaited()


def _a_plain_evaluation() -> Evaluation:
    return replace(
        an_evaluation(),
        target=TargetConfiguration(kind=TargetKind.LITELLM, profile="gw", model="gpt-4.1-mini"),
    )


def _a_case_with_variables():
    return replace(
        a_trajectory_case(),
        details=EvaluationCaseDetails(variables={"customerName": "Ana", "topic": "billing"}),
    )
