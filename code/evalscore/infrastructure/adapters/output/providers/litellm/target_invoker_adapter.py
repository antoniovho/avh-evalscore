import asyncio
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from litellm import acompletion, completion_cost

from evalscore.application.ports.output.providers.target_invoker_port import TargetInvokerPort
from evalscore.config import ProviderProfilesSettings
from evalscore.domain.model.evaluations.agent_toolset import ModelParameters
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.prompts.prompt_reference import PromptSnapshot, PromptSource
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TargetInvocationResult,
    TraceStep,
    TraceStepKind,
)
from evalscore.infrastructure.adapters.output.providers.common.configuration import (
    _get_litellm_profile,
    _litellm_route,
    _required_target_model,
)
from evalscore.infrastructure.adapters.output.providers.common.messages import _messages_for_case
from evalscore.infrastructure.adapters.output.providers.common.tracing import (
    _field,
    _response_for_trace,
    _tool_calls_from_message,
    _trace_json,
    _usage_from_response,
)
from evalscore.infrastructure.adapters.output.providers.litellm.agent_loop import (
    AGENT_STEP_ID,
    AgentLoop,
    ModelTurn,
)


class LiteLLMTargetInvokerAdapter(TargetInvokerPort):
    """Invoke a configured model through LiteLLM."""

    def __init__(self, profiles: ProviderProfilesSettings) -> None:
        self._profiles = profiles

    async def invoke(
        self,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        cancellation: asyncio.Event,
        *,
        prompt: PromptSnapshot | None = None,
    ) -> TargetInvocationResult:
        """Submit the case and retain a credential-free model interaction trace.

        Targets with a toolset run as agents: the simulated tools answer the model's
        tool calls until it replies without calling tools or the turn limit is reached.
        A LOCAL prompt is rendered with the case variables and sent before the case
        messages; a LITELLM prompt is applied by the gateway with the pinned version.
        """
        _raise_if_cancelled(cancellation)
        target = evaluation.target
        profile = _get_litellm_profile(self._profiles, target.profile)
        model = _required_target_model(evaluation)
        request: dict[str, Any] = {
            "model": _litellm_route(model, profile.api_base),
            "api_key": profile.api_key.get_secret_value(),
            "api_base": str(profile.api_base) if profile.api_base is not None else None,
            **_parameters(target.parameters),
        }
        metadata = {"target_kind": TargetKind.LITELLM.value, "profile": target.profile}
        messages = _messages_for_case(evaluation_case)
        if prompt is not None:
            metadata |= {
                "prompt_source": prompt.source.value,
                "prompt_id": prompt.prompt_id,
                "prompt_version": str(prompt.version),
            }
            messages = _apply_prompt(prompt, evaluation_case, messages, request)
        if target.toolset is None:
            turn = await _call_model(request, model, messages, metadata, "model-1", cancellation)
            content = _field(turn.message, "content")
            if not isinstance(content, str) or not content:
                raise RuntimeError("LiteLLM target returned an empty response")
            return TargetInvocationResult(output=content, trace=EvaluationTrace(steps=(turn.step,)))
        loop = AgentLoop(toolset=target.toolset, max_turns=target.max_agent_turns, agent_name=model)
        tools = loop.function_tools()

        async def call_agent_model(conversation: list[dict[str, Any]], number: int) -> ModelTurn:
            turn = await _call_model(
                {**request, "tools": tools},
                model,
                conversation,
                metadata,
                f"model-{number}",
                cancellation,
            )
            return ModelTurn(
                step=replace(turn.step, parent_id=AGENT_STEP_ID),
                message=turn.message,
            )

        return await loop.run(messages, call_agent_model)


def _apply_prompt(
    prompt: PromptSnapshot,
    evaluation_case: EvaluationCase,
    messages: list[dict[str, str]],
    request: dict[str, Any],
) -> list[dict[str, str]]:
    """Return the messages to send, delegating LITELLM prompts to the gateway."""
    variables = evaluation_case.details.variables
    if prompt.source is PromptSource.LITELLM:
        request["extra_body"] = {
            "prompt_id": prompt.prompt_id,
            "prompt_version": prompt.version,
            "prompt_variables": dict(variables),
        }
        return messages
    rendered = [
        {"role": message.role.value, "content": message.content}
        for message in prompt.render(variables)
    ]
    return rendered + messages


async def _call_model(
    request: dict[str, Any],
    model: str,
    messages: list[dict[str, Any]],
    metadata: dict[str, str],
    step_id: str,
    cancellation: asyncio.Event,
) -> ModelTurn:
    _raise_if_cancelled(cancellation)
    started_at = datetime.now(UTC)
    response = await acompletion(**request, messages=messages)
    finished_at = datetime.now(UTC)
    _raise_if_cancelled(cancellation)
    message = response.choices[0].message
    trace_input: dict[str, object] = {"model": model, "messages": messages}
    if "tools" in request:
        trace_input["tools"] = [tool["function"]["name"] for tool in request["tools"]]
    return ModelTurn(
        step=TraceStep(
            kind=TraceStepKind.MODEL,
            name=model,
            input=_trace_json(trace_input),
            output=_trace_json(_response_for_trace(response)),
            started_at=started_at,
            finished_at=finished_at,
            metadata=metadata,
            step_id=step_id,
            usage=_usage_from_response(response),
            cost_usd=_response_cost(response),
            tool_calls=_tool_calls_from_message(message),
        ),
        message=message,
    )


def _parameters(parameters: ModelParameters | None) -> dict[str, float | int]:
    if parameters is None:
        return {}
    values = {
        "temperature": parameters.temperature,
        "max_tokens": parameters.max_tokens,
        "top_p": parameters.top_p,
        "seed": parameters.seed,
    }
    return {name: value for name, value in values.items() if value is not None}


def _raise_if_cancelled(cancellation: asyncio.Event) -> None:
    if cancellation.is_set():
        raise asyncio.CancelledError


def _response_cost(response: object) -> float | None:
    """Price the response with LiteLLM's model cost map, when the model is known."""
    try:
        return float(completion_cost(completion_response=response))
    except Exception:
        return None
