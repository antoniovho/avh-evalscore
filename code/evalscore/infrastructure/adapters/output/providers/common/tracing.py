import json


def _response_for_trace(response: object) -> object:
    """Return a serializable provider response without credentials or headers."""
    model_dump = getattr(response, "model_dump", None)
    if callable(model_dump):
        return model_dump(exclude_none=True)
    return response


def _trace_json(value: object) -> str:
    """Bound and redact a trace payload before durable persistence.

    The profile/API key and HTTP headers are intentionally not part of the
    payload.  This still preserves the model request and its tool-call/output
    response, which is the evidence needed for trajectory and orchestration
    evaluations.
    """
    encoded = json.dumps(_redact_trace_value(value), ensure_ascii=False, default=str)
    maximum_length = 50_000
    if len(encoded) <= maximum_length:
        return encoded
    return encoded[: maximum_length - 14] + "…[truncated]"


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
