"""Deterministic efficiency of a target trace: calls, redundancy, loops, tokens and latency."""

import json
from dataclasses import dataclass

from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace, TraceStepKind

# Longer repeated sequences are not reported as loops; the cap keeps detection linear.
MAX_LOOP_PERIOD = 10

type ToolCallKey = tuple[str, str | None]


@dataclass(frozen=True)
class EfficiencyReport:
    """How much work the target needed to answer one attempt."""

    model_calls: int
    tool_calls: int
    redundant_tool_calls: int
    loops_detected: int
    total_tokens: int
    cost_usd: float | None
    latency_ms: int
    ttft_ms: int | None

    @classmethod
    def from_trace(cls, trace: EvaluationTrace) -> "EfficiencyReport":
        """Measure a trace; tool calls come from TOOL steps, else from model requests."""
        usage = trace.usage_totals()
        calls = tool_call_keys(trace)
        model_steps = [step for step in trace.steps if step.kind is TraceStepKind.MODEL]
        latency_ms = (
            int(
                (
                    max(step.finished_at for step in trace.steps)
                    - min(step.started_at for step in trace.steps)
                ).total_seconds()
                * 1000
            )
            if trace.steps
            else 0
        )
        return cls(
            model_calls=usage.model_calls,
            tool_calls=len(calls),
            redundant_tool_calls=_redundant_calls(calls),
            loops_detected=_loops(calls),
            total_tokens=usage.total_tokens,
            cost_usd=usage.cost_usd,
            latency_ms=latency_ms,
            ttft_ms=model_steps[0].ttft_ms if model_steps else None,
        )


def tool_call_keys(trace: EvaluationTrace) -> tuple[ToolCallKey, ...]:
    """Return the executed tool calls as ``(name, canonical JSON arguments)`` in order.

    Traces with TOOL steps describe what ran; otherwise the calls requested by the
    model steps are the only evidence of tool use.
    """
    tool_steps = [step for step in trace.steps if step.kind is TraceStepKind.TOOL]
    if tool_steps:
        return tuple((step.name or "", _canonical_arguments(step.input)) for step in tool_steps)
    return tuple(
        (call.name, _canonical_arguments(call.arguments))
        for step in trace.steps
        if step.kind is TraceStepKind.MODEL
        for call in step.tool_calls
    )


def _canonical_arguments(arguments: str | None) -> str | None:
    if arguments is None:
        return None
    try:
        return json.dumps(json.loads(arguments), sort_keys=True, separators=(",", ":"))
    except ValueError:
        return arguments


def _redundant_calls(calls: tuple[ToolCallKey, ...]) -> int:
    seen: set[ToolCallKey] = set()
    redundant = 0
    for call in calls:
        redundant += call in seen
        seen.add(call)
    return redundant


def _loops(calls: tuple[ToolCallKey, ...]) -> int:
    """Count runs where a call sequence of up to ``MAX_LOOP_PERIOD`` calls repeats back to back."""
    loops = 0
    index = 0
    while index < len(calls):
        period = next(
            (
                size
                for size in range(1, min(MAX_LOOP_PERIOD, (len(calls) - index) // 2) + 1)
                if calls[index : index + size] == calls[index + size : index + 2 * size]
            ),
            None,
        )
        if period is None:
            index += 1
            continue
        loops += 1
        pattern = calls[index : index + period]
        index += 2 * period
        while calls[index : index + period] == pattern:
            index += period
    return loops
