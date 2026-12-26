"""Agent loop that answers a model's tool calls with simulated tools and traces every step."""

import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, NoReturn

from evalscore.domain.model.evaluations.agent_toolset import AgentToolset, SimulatedTool
from evalscore.domain.model.exceptions.target_invocation_error import TargetInvocationError
from evalscore.domain.model.traces.evaluation_trace import (
    MAX_TRACE_STEPS,
    EvaluationTrace,
    TargetInvocationResult,
    TraceStep,
    TraceStepKind,
    TraceStepStatus,
)
from evalscore.infrastructure.adapters.output.providers.common.tracing import (
    _field,
    _trace_json,
)

AGENT_STEP_ID = "agent"
_EMPTY_PARAMETERS: Mapping[str, object] = {"type": "object", "properties": {}}

type ModelCall = Callable[[list[dict[str, Any]], int], Awaitable["ModelTurn"]]


@dataclass(frozen=True)
class ModelTurn:
    """One model reply: its MODEL trace step and the raw assistant message."""

    step: TraceStep
    message: object


@dataclass(frozen=True)
class _ToolOutcome:
    output: str | None
    error: str | None

    @property
    def content(self) -> str:
        """Return what the model reads back: the output, or the error as JSON."""
        return self.output if self.output is not None else json.dumps({"error": self.error})


@dataclass
class AgentLoop:
    """Run model turns until the model answers or the turn limit is reached.

    Holds the steps of one invocation: build a new loop per target invocation.
    """

    toolset: AgentToolset
    max_turns: int
    agent_name: str
    _steps: list[TraceStep] = field(default_factory=list)

    def function_tools(self) -> list[dict[str, Any]]:
        """Return the toolset in the OpenAI function-calling format."""
        return [_function_tool(tool) for tool in self.toolset.tools]

    async def run(
        self, messages: list[dict[str, Any]], call_model: ModelCall
    ) -> TargetInvocationResult:
        """Return the final answer, or raise with the partial trace when there is none."""
        conversation = list(messages)
        started_at = datetime.now(UTC)
        for turn in range(1, self.max_turns + 1):
            model_turn = await call_model(list(conversation), turn)
            self._steps.append(model_turn.step)
            raw_calls = _raw_tool_calls(model_turn.message)
            if len(self._steps) + len(raw_calls) >= MAX_TRACE_STEPS:
                self._fail(messages, started_at, f"agent trace exceeded {MAX_TRACE_STEPS} steps")
            if not raw_calls:
                content = _field(model_turn.message, "content")
                if not isinstance(content, str) or not content.strip():
                    self._fail(messages, started_at, "LiteLLM target returned an empty response")
                return TargetInvocationResult(
                    output=content,
                    trace=self._trace(messages, started_at, output=content),
                )
            conversation.append(_assistant_message(model_turn.message, raw_calls))
            for call_id, name, arguments in raw_calls:
                conversation.append(self._answer(turn, call_id, name, arguments))
        self._fail(
            messages,
            started_at,
            f"agent reached maxAgentTurns ({self.max_turns}) with pending tool calls",
        )

    def _answer(self, turn: int, call_id: str, name: str, arguments: str) -> dict[str, Any]:
        started_at = datetime.now(UTC)
        outcome = _simulate(self.toolset.tool(name), name, arguments)
        tool_number = sum(step.kind is TraceStepKind.TOOL for step in self._steps) + 1
        self._steps.append(
            TraceStep(
                kind=TraceStepKind.TOOL,
                name=name,
                input=arguments,
                output=outcome.output,
                started_at=started_at,
                finished_at=datetime.now(UTC),
                metadata={"model_step_id": f"model-{turn}", "call_id": call_id},
                step_id=f"tool-{tool_number}",
                parent_id=AGENT_STEP_ID,
                status=TraceStepStatus.OK if outcome.error is None else TraceStepStatus.ERROR,
                error=outcome.error,
            )
        )
        return {"role": "tool", "tool_call_id": call_id, "content": outcome.content}

    def _fail(self, messages: list[dict[str, Any]], started_at: datetime, error: str) -> NoReturn:
        raise TargetInvocationError(error, self._trace(messages, started_at, error=error))

    def _trace(
        self,
        messages: list[dict[str, Any]],
        started_at: datetime,
        *,
        output: str | None = None,
        error: str | None = None,
    ) -> EvaluationTrace:
        root = TraceStep(
            kind=TraceStepKind.AGENT,
            name=self.agent_name,
            input=_trace_json({"messages": messages, "tools": list(self.toolset.names)}),
            output=output,
            started_at=started_at,
            finished_at=max([datetime.now(UTC), *(step.finished_at for step in self._steps)]),
            step_id=AGENT_STEP_ID,
            status=TraceStepStatus.OK if error is None else TraceStepStatus.ERROR,
            error=error,
        )
        return EvaluationTrace(steps=(root, *self._steps))


def _function_tool(tool: SimulatedTool) -> dict[str, Any]:
    function: dict[str, Any] = {
        "name": tool.name,
        "parameters": dict(tool.parameters) if tool.parameters is not None else _EMPTY_PARAMETERS,
    }
    if tool.description is not None:
        function["description"] = tool.description
    return {"type": "function", "function": function}


def _raw_tool_calls(message: object) -> list[tuple[str, str, str]]:
    """Return ``(id, name, arguments)`` for each requested call, numbering missing ids."""
    calls = _field(message, "tool_calls")
    if not isinstance(calls, list):
        return []
    raw = []
    for index, call in enumerate(calls, start=1):
        function = _field(call, "function")
        name = _field(function, "name")
        arguments = _field(function, "arguments")
        call_id = _field(call, "id")
        raw.append(
            (
                call_id if isinstance(call_id, str) and call_id else f"call-{index}",
                name if isinstance(name, str) else "",
                arguments if isinstance(arguments, str) else "",
            )
        )
    return raw


def _assistant_message(message: object, calls: list[tuple[str, str, str]]) -> dict[str, Any]:
    content = _field(message, "content")
    return {
        "role": "assistant",
        "content": content if isinstance(content, str) else None,
        "tool_calls": [
            {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}}
            for call_id, name, arguments in calls
        ],
    }


def _simulate(tool: SimulatedTool | None, name: str, arguments: str) -> _ToolOutcome:
    if tool is None:
        return _ToolOutcome(None, f"unknown tool '{name}'")
    try:
        parsed = json.loads(arguments or "{}")
    except ValueError:
        return _ToolOutcome(None, f"tool '{name}' received invalid JSON arguments")
    if not isinstance(parsed, dict):
        return _ToolOutcome(None, f"tool '{name}' arguments must be a JSON object")
    output = tool.respond(parsed)
    if output is None:
        return _ToolOutcome(None, f"no simulated response of tool '{name}' matches the arguments")
    return _ToolOutcome(output, None)
