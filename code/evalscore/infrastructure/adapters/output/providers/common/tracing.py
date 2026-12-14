import json

from evalscore.domain.model.traces.evaluation_trace import (
    MAX_TOOL_CALL_FIELD_LENGTH,
    MAX_TOOL_CALLS_PER_STEP,
    TokenUsage,
    ToolCall,
)


def _response_for_trace(response: object) -> object:
    """Return a serializable provider response without credentials or headers."""
    model_dump = getattr(response, "model_dump", None)
    if callable(model_dump):
        return model_dump(exclude_none=True)
    return response


def _trace_json(value: object) -> str:
    """Serialize a redacted trace payload without truncating its evidence.

    The profile/API key and HTTP headers are intentionally not part of the
    payload.  This still preserves the model request and its tool-call/output
    response, which is the evidence needed for trajectory and orchestration
    evaluations. Storage limits are applied when the result is persisted.
    """
    return json.dumps(_redact_trace_value(value), ensure_ascii=False, default=str)


def _redact_trace_value(value: object) -> object:
    """Recursively suppress fields that can contain transport credentials."""
    sensitive = {"api_key", "authorization", "token", "password", "secret"}
    if isinstance(value, dict):
        return {
            str(key): "[REDACTED]" if str(key).lower() in sensitive else _redact_trace_value(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact_trace_value(item) for item in value]
    if isinstance(value, tuple):
        return [_redact_trace_value(item) for item in value]
    return value


def _field(value: object, key: str) -> object:
    """Read a key from a provider response that may be a mapping or an object."""
    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)


def _int_field(value: object, key: str) -> int:
    number = _field(value, key)
    return number if isinstance(number, int) and number >= 0 else 0


def _usage_from_response(response: object) -> TokenUsage | None:
    """Extract token usage from an OpenAI-compatible chat completion."""
    usage = _field(response, "usage")
    if usage is None:
        return None
    prompt = _int_field(usage, "prompt_tokens")
    completion = _int_field(usage, "completion_tokens")
    return TokenUsage(
        prompt_tokens=prompt,
        completion_tokens=completion,
        total_tokens=_int_field(usage, "total_tokens") or prompt + completion,
        cached_tokens=_int_field(_field(usage, "prompt_tokens_details"), "cached_tokens"),
    )


def _tool_calls_from_message(message: object) -> tuple[ToolCall, ...]:
    """Extract the tool calls requested by an OpenAI-compatible assistant message."""
    calls = _field(message, "tool_calls")
    if not isinstance(calls, list):
        return ()
    tool_calls = []
    for call in calls[:MAX_TOOL_CALLS_PER_STEP]:
        function = _field(call, "function")
        name = _field(function, "name")
        if not isinstance(name, str) or not name.strip():
            continue
        arguments = _field(function, "arguments")
        call_id = _field(call, "id")
        tool_calls.append(
            ToolCall(
                name=name[:MAX_TOOL_CALL_FIELD_LENGTH],
                arguments=arguments if isinstance(arguments, str) else None,
                call_id=call_id[:MAX_TOOL_CALL_FIELD_LENGTH]
                if isinstance(call_id, str) and call_id
                else None,
            )
        )
    return tuple(tool_calls)


def _cost_from_header(value: str | None) -> float | None:
    """Parse the response cost a LiteLLM proxy reports in ``x-litellm-response-cost``."""
    if value is None:
        return None
    try:
        cost = float(value)
    except ValueError:
        return None
    return cost if cost >= 0 else None
