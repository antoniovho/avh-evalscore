import asyncio
import json
from datetime import UTC, datetime

import httpx

from evalscore.application.ports.output.providers.target_invoker_port import TargetInvokerPort
from evalscore.config import AillmRuntimeProfile, ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.prompts.prompt_reference import PromptSnapshot
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TargetInvocationResult,
    TraceStep,
    TraceStepKind,
)
from evalscore.infrastructure.adapters.output.providers.common.configuration import (
    _get_aillm_runtime_profile,
    _required_target_model,
)
from evalscore.infrastructure.adapters.output.providers.common.messages import _messages_for_case
from evalscore.infrastructure.adapters.output.providers.common.tracing import (
    _cost_from_header,
    _tool_calls_from_message,
    _trace_json,
    _usage_from_response,
)


class AillmRuntimeTargetInvokerAdapter(TargetInvokerPort):
    """Execute AILLM Runtime's model/MCP loop and retain its complete evidence."""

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
        _raise_if_cancelled(cancellation)
        profile = _get_aillm_runtime_profile(self._profiles, evaluation.target.profile)
        headers = {"Authorization": f"Bearer {profile.api_key.get_secret_value()}"}
        timeout = httpx.Timeout(profile.timeout_seconds)
        async with httpx.AsyncClient(follow_redirects=False, timeout=timeout) as client:
            catalogue, catalogue_step = await _aillm_list_tools(
                client, profile, headers, evaluation.target.profile
            )
            _raise_if_cancelled(cancellation)
            available_tools = catalogue
            messages = _messages_for_case(evaluation_case)
            steps = [catalogue_step]
            for turn in range(1, profile.max_agent_turns + 1):
                _raise_if_cancelled(cancellation)
                request = {
                    "model": _required_target_model(evaluation),
                    "messages": messages,
                    "tools": [_aillm_openai_tool(tool) for tool in available_tools],
                    "tool_choice": "auto",
                    "temperature": 0,
                }
                started_at = datetime.now(UTC)
                response = await client.post(
                    f"{str(profile.api_base).rstrip('/')}/v1/chat/completions",
                    json=request,
                    headers=headers,
                )
                finished_at = datetime.now(UTC)
                _raise_if_cancelled(cancellation)
                response.raise_for_status()
                payload = response.json()
                message = _aillm_assistant_message(payload)
                model_step_id = f"model-{turn}"
                steps.append(
                    TraceStep(
                        kind=TraceStepKind.MODEL,
                        name=_required_target_model(evaluation),
                        input=_trace_json(request),
                        output=_trace_json(payload),
                        started_at=started_at,
                        finished_at=finished_at,
                        metadata={
                            "target_kind": TargetKind.AILLM_RUNTIME.value,
                            "profile": evaluation.target.profile,
                            "turn": str(turn),
                        },
                        step_id=model_step_id,
                        usage=_usage_from_response(payload),
                        cost_usd=_cost_from_header(response.headers.get("x-litellm-response-cost")),
                        tool_calls=_tool_calls_from_message(message),
                    )
                )
                calls = _aillm_tool_calls(message)
                if not calls:
                    content = message.get("content")
                    if not isinstance(content, str) or not content:
                        raise RuntimeError("AILLM Runtime returned an empty assistant response")
                    return TargetInvocationResult(
                        output=content,
                        trace=EvaluationTrace(steps=tuple(steps)),
                    )

                messages.append(_aillm_history_message(message))
                available_tools = await _aillm_invoke_tool_calls(
                    client,
                    profile,
                    headers,
                    evaluation.target.profile,
                    calls,
                    available_tools,
                    catalogue,
                    messages,
                    steps,
                    cancellation,
                    model_step_id,
                )
        raise RuntimeError("AILLM Runtime reached the configured maximum agent turns")


def _raise_if_cancelled(cancellation: asyncio.Event) -> None:
    if cancellation.is_set():
        raise asyncio.CancelledError


async def _aillm_invoke_tool_calls(
    client: httpx.AsyncClient,
    profile: AillmRuntimeProfile,
    headers: dict[str, str],
    profile_name: str,
    calls: list[dict[str, object]],
    available_tools: list[dict[str, object]],
    catalogue: list[dict[str, object]],
    messages: list[dict[str, object]],
    steps: list[TraceStep],
    cancellation: asyncio.Event,
    parent_step_id: str,
) -> list[dict[str, object]]:
    """Invoke model-requested tools and update the conversation trace."""
    for index, call in enumerate(calls, start=1):
        tool_step_id = f"{parent_step_id}-tool-{index}"
        _raise_if_cancelled(cancellation)
        _, tool_request = _aillm_tool_request(call, available_tools)
        tool_started_at = datetime.now(UTC)
        tool_response = await client.post(
            f"{str(profile.api_base).rstrip('/')}/mcp-rest/tools/call",
            json=tool_request,
            headers=headers,
        )
        tool_finished_at = datetime.now(UTC)
        _raise_if_cancelled(cancellation)
        tool_response.raise_for_status()
        tool_payload = tool_response.json()
        tool_content = _aillm_tool_content(tool_payload)
        steps.append(
            TraceStep(
                kind=TraceStepKind.TOOL,
                name=tool_request["name"],
                input=_trace_json(tool_request),
                output=_trace_json(tool_payload),
                started_at=tool_started_at,
                finished_at=tool_finished_at,
                metadata={"profile": profile_name},
                step_id=tool_step_id,
                parent_id=parent_step_id,
            )
        )
        call_id = call.get("id")
        if not isinstance(call_id, str) or not call_id:
            raise RuntimeError("AILLM Runtime returned a tool call without an id")
        messages.append({"role": "tool", "tool_call_id": call_id, "content": tool_content})
        discovered = _aillm_discovered_tools(tool_request["name"], tool_content, catalogue)
        if discovered:
            available_tools = discovered
            steps.append(
                TraceStep(
                    kind=TraceStepKind.AGENT,
                    name="available_tools_after_search",
                    input=None,
                    output=_trace_json({"tool_names": [tool["name"] for tool in discovered]}),
                    started_at=tool_finished_at,
                    finished_at=tool_finished_at,
                    metadata={"profile": profile_name},
                    step_id=f"{tool_step_id}-discovery",
                    parent_id=tool_step_id,
                )
            )
    return available_tools


async def _aillm_list_tools(
    client: httpx.AsyncClient,
    profile: AillmRuntimeProfile,
    headers: dict[str, str],
    profile_name: str,
) -> tuple[list[dict[str, object]], TraceStep]:
    started_at = datetime.now(UTC)
    response = await client.get(
        f"{str(profile.api_base).rstrip('/')}/mcp-rest/tools/list",
        headers=headers,
    )
    finished_at = datetime.now(UTC)
    response.raise_for_status()
    payload = response.json()
    tools = _aillm_tools(payload)
    return tools, TraceStep(
        kind=TraceStepKind.AGENT,
        name="mcp_tools_list",
        input=_trace_json({"method": "GET", "path": "/mcp-rest/tools/list"}),
        output=_trace_json({"tool_count": len(tools), "tools": tools}),
        started_at=started_at,
        finished_at=finished_at,
        metadata={"profile": profile_name},
        step_id="tools-list",
    )


def _aillm_tools(payload: object) -> list[dict[str, object]]:
    if not isinstance(payload, dict):
        raise RuntimeError("AILLM Runtime tools/list returned an invalid response")
    data = payload.get("tools")
    if data is None and isinstance(payload.get("data"), dict):
        data = payload["data"].get("tools")
    if not isinstance(data, list):
        raise RuntimeError("AILLM Runtime tools/list did not return a tools array")
    tools = [tool for tool in data if isinstance(tool, dict) and isinstance(tool.get("name"), str)]
    if not tools:
        raise RuntimeError("AILLM Runtime profile has no visible MCP tools")
    return tools


def _aillm_openai_tool(tool: dict[str, object]) -> dict[str, object]:
    schema = tool.get("inputSchema")
    parameters = schema if isinstance(schema, dict) else {"type": "object", "properties": {}}
    return {
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool.get("description") or tool["name"],
            "parameters": parameters,
        },
    }


def _aillm_assistant_message(payload: object) -> dict[str, object]:
    try:
        message = payload["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as error:
        raise RuntimeError("AILLM Runtime returned an invalid chat response") from error
    if not isinstance(message, dict):
        raise RuntimeError("AILLM Runtime returned an invalid assistant message")
    return message


def _aillm_tool_calls(message: dict[str, object]) -> list[dict[str, object]]:
    calls = message.get("tool_calls", [])
    if not isinstance(calls, list) or not all(isinstance(call, dict) for call in calls):
        raise RuntimeError("AILLM Runtime returned invalid tool calls")
    return calls


def _aillm_history_message(message: dict[str, object]) -> dict[str, object]:
    return {key: message[key] for key in ("role", "content", "tool_calls") if key in message}


def _aillm_tool_request(
    call: dict[str, object], tools: list[dict[str, object]]
) -> tuple[dict[str, object], dict[str, object]]:
    function = call.get("function")
    if not isinstance(function, dict) or not isinstance(function.get("name"), str):
        raise RuntimeError("AILLM Runtime returned a tool call without a function name")
    name = function["name"]
    tool = next((candidate for candidate in tools if candidate["name"] == name), None)
    if tool is None:
        raise RuntimeError(f"AILLM Runtime requested an unlisted MCP tool '{name}'")
    raw_arguments = function.get("arguments", "{}")
    try:
        arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
    except json.JSONDecodeError as error:
        raise RuntimeError("AILLM Runtime returned invalid JSON tool arguments") from error
    if not isinstance(arguments, dict):
        raise RuntimeError("AILLM Runtime tool arguments must be an object")
    request: dict[str, object] = {"name": name, "arguments": arguments}
    mcp_info = tool.get("mcp_info")
    if isinstance(mcp_info, dict) and isinstance(mcp_info.get("server_id"), str):
        request["server_id"] = mcp_info["server_id"]
    return tool, request


def _aillm_tool_content(payload: object) -> str:
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, dict):
            content = data.get("content")
            if isinstance(content, list):
                texts = [
                    item.get("text")
                    for item in content
                    if isinstance(item, dict) and isinstance(item.get("text"), str)
                ]
                if texts:
                    return "\n".join(texts)
        return _trace_json(data)
    return _trace_json(payload)


def _aillm_discovered_tools(
    tool_name: object,
    content: str,
    catalogue: list[dict[str, object]],
) -> list[dict[str, object]]:
    if tool_name != "mcp_tool_search":
        return []
    try:
        candidates = json.loads(content)
    except json.JSONDecodeError:
        return []
    if not isinstance(candidates, list):
        return []
    names = {
        candidate.get("name")
        for candidate in candidates
        if isinstance(candidate, dict) and isinstance(candidate.get("name"), str)
    }
    return [tool for tool in catalogue if tool["name"] in names]
