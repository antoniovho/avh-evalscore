from collections.abc import Mapping

from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TokenUsage,
    ToolCall,
    TraceStep,
    TraceStepKind,
    TraceStepStatus,
)
from evalscore.infrastructure.adapters.output.commons.persistence.values import (
    _as_list,
    _as_mapping,
    _as_mapping_value,
    _as_optional_string,
    _as_string,
)


def trace_to_payload(trace: EvaluationTrace | None) -> dict[str, object] | None:
    """Serialize optional invocation evidence for immutable result persistence."""
    if trace is None:
        return None
    return {
        "steps": [
            {
                "kind": step.kind.value,
                "name": step.name,
                "input": step.input,
                "output": step.output,
                "started_at": step.started_at.isoformat(),
                "finished_at": step.finished_at.isoformat(),
                "metadata": dict(step.metadata),
                "truncated": step.truncated,
                "id": step.step_id,
                "parent_id": step.parent_id,
                "status": step.status.value,
                "error": step.error,
                "usage": _usage_to_payload(step.usage),
                "cost_usd": step.cost_usd,
                "ttft_ms": step.ttft_ms,
                "tool_calls": [
                    {"id": call.call_id, "name": call.name, "arguments": call.arguments}
                    for call in step.tool_calls
                ],
            }
            for step in trace.steps
        ]
    }


def trace_from_payload(payload: Mapping[str, object] | None) -> EvaluationTrace | None:
    """Rehydrate persisted invocation evidence when it exists."""
    if payload is None:
        return None
    from datetime import datetime

    return EvaluationTrace(
        steps=tuple(
            TraceStep(
                kind=TraceStepKind(_as_string(step, "kind")),
                name=_as_optional_string(step, "name"),
                input=_as_optional_string(step, "input"),
                output=_as_optional_string(step, "output"),
                started_at=datetime.fromisoformat(_as_string(step, "started_at")),
                finished_at=datetime.fromisoformat(_as_string(step, "finished_at")),
                metadata={
                    key: value
                    for key, value in _as_mapping(step, "metadata").items()
                    if isinstance(key, str) and isinstance(value, str)
                },
                truncated=step.get("truncated") is True,
                step_id=_as_optional_string(step, "id"),
                parent_id=_as_optional_string(step, "parent_id"),
                status=TraceStepStatus(step.get("status") or TraceStepStatus.OK.value),
                error=_as_optional_string(step, "error"),
                usage=_usage_from_payload(step.get("usage")),
                cost_usd=_optional_float(step.get("cost_usd")),
                ttft_ms=step.get("ttft_ms") if isinstance(step.get("ttft_ms"), int) else None,
                tool_calls=tuple(
                    ToolCall(
                        name=_as_string(call, "name"),
                        arguments=_as_optional_string(call, "arguments"),
                        call_id=_as_optional_string(call, "id"),
                    )
                    for call in (
                        _as_mapping_value(raw_call, "tool call")
                        for raw_call in step.get("tool_calls") or []
                    )
                ),
            )
            for step in (
                _as_mapping_value(raw_step, "trace step") for raw_step in _as_list(payload, "steps")
            )
        )
    )


def _usage_to_payload(usage: TokenUsage | None) -> dict[str, int] | None:
    if usage is None:
        return None
    return {
        "prompt_tokens": usage.prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "total_tokens": usage.total_tokens,
        "cached_tokens": usage.cached_tokens,
    }


def _usage_from_payload(payload: object) -> TokenUsage | None:
    if not isinstance(payload, Mapping):
        return None
    return TokenUsage(
        prompt_tokens=int(payload.get("prompt_tokens", 0)),
        completion_tokens=int(payload.get("completion_tokens", 0)),
        total_tokens=int(payload.get("total_tokens", 0)),
        cached_tokens=int(payload.get("cached_tokens", 0)),
    )


def _optional_float(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None
