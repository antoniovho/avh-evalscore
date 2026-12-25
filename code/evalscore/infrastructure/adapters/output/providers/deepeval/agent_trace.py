"""Translate target traces into the tool calls and span tree DeepEval agent metrics read."""

import json
from typing import Any

from deepeval.test_case import ToolCall

from evalscore.domain.model.evaluations.agent_toolset import AgentToolset
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TraceStep,
    TraceStepKind,
)

_SPAN_TYPES = {
    TraceStepKind.AGENT: "agent",
    TraceStepKind.MODEL: "llm",
    TraceStepKind.TOOL: "tool",
}


def tools_called(trace: EvaluationTrace) -> list[ToolCall]:
    """Return the executed tool calls; without TOOL steps, the calls the model requested."""
    tool_steps = [step for step in trace.steps if step.kind is TraceStepKind.TOOL]
    if tool_steps:
        return [
            ToolCall(
                name=step.name or "tool",
                input_parameters=_arguments(step.input),
                output=step.output if step.error is None else {"error": step.error},
            )
            for step in tool_steps
        ]
    return [
        ToolCall(name=call.name, input_parameters=_arguments(call.arguments))
        for step in trace.steps
        if step.kind is TraceStepKind.MODEL
        for call in step.tool_calls
    ]


def expected_tools(evaluation_case: EvaluationCase) -> list[ToolCall]:
    """Return the case's expected tools, with their arguments when defined."""
    return [
        ToolCall(
            name=tool.name,
            input_parameters=dict(tool.arguments) if tool.arguments is not None else None,
        )
        for tool in evaluation_case.details.expected_tools
    ]


def available_tools(toolset: AgentToolset | None, trace: EvaluationTrace) -> list[ToolCall]:
    """Return the target toolset or, for targets without one, the distinct tools traced."""
    if toolset is not None:
        return [
            ToolCall(
                name=tool.name,
                description=tool.description,
                input_parameters=dict(tool.parameters) if tool.parameters is not None else None,
            )
            for tool in toolset.tools
        ]
    names = dict.fromkeys(call.name for call in tools_called(trace))
    return [ToolCall(name=name) for name in names]


def trace_dict(trace: EvaluationTrace, case_input: str, output: str) -> dict[str, Any]:
    """Return the trace as DeepEval's nested span dictionary.

    A single AGENT root is kept as is; otherwise a root agent span wraps the top-level
    steps so the metrics always see one task with its input and final output.
    """
    known = {step.step_id for step in trace.steps if step.step_id is not None}
    children: dict[str | None, list[TraceStep]] = {}
    for step in trace.steps:
        parent = step.parent_id if step.parent_id in known else None
        children.setdefault(parent, []).append(step)

    def span(step: TraceStep) -> dict[str, Any]:
        nested = children.get(step.step_id, []) if step.step_id is not None else []
        return {**_span_fields(step), "children": [span(child) for child in nested]}

    roots = children.get(None, [])
    if len(roots) == 1 and roots[0].kind is TraceStepKind.AGENT:
        return span(roots[0])
    return {
        "name": "target",
        "type": "agent",
        "input": case_input,
        "output": output,
        "children": [span(root) for root in roots],
    }


def _span_fields(step: TraceStep) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "name": step.name or step.kind.value.lower(),
        "type": _SPAN_TYPES[step.kind],
        "error": step.error,
    }
    if step.kind is TraceStepKind.MODEL:
        # Model inputs repeat the whole conversation; the span tree already carries it.
        fields["output"] = _assistant_content(step.output)
        fields["tools_called"] = [
            {"name": call.name, "input_parameters": _arguments(call.arguments)}
            for call in step.tool_calls
        ]
    elif step.kind is TraceStepKind.TOOL:
        fields["input"] = _arguments(step.input)
        fields["output"] = step.output
    else:
        fields["input"] = step.input
        fields["output"] = step.output
    return fields


def _arguments(arguments: str | None) -> dict[str, Any] | None:
    if arguments is None:
        return None
    try:
        parsed = json.loads(arguments)
    except ValueError:
        return {"arguments": arguments}
    return parsed if isinstance(parsed, dict) else {"arguments": parsed}


def _assistant_content(output: str | None) -> str | None:
    """Return the assistant text of an OpenAI-style response, or the raw output."""
    if output is None:
        return None
    try:
        response = json.loads(output)
        content = response["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        return output
    return content if isinstance(content, str) else None
