import asyncio
from datetime import datetime

import httpx

from evalscore.application.ports.output.providers.target_invoker_port import TargetInvokerPort
from evalscore.config import ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.exceptions.invalid_evaluation_trace_error import (
    InvalidEvaluationTraceError,
)
from evalscore.domain.model.prompts.prompt_reference import PromptSnapshot
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TargetInvocationResult,
    TokenUsage,
    ToolCall,
    TraceStep,
    TraceStepKind,
    TraceStepStatus,
)


class HttpTargetInvokerAdapter(TargetInvokerPort):
    """Invoke a fixed profile endpoint and validate its normalized response envelope."""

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
        """Submit one case to the configured endpoint without following redirects."""
        _raise_if_cancelled(cancellation)
        try:
            profile = self._profiles.http_target_profiles[evaluation.target.profile]
        except KeyError as error:
            raise RuntimeError(
                f"HTTP target profile '{evaluation.target.profile}' is not configured"
            ) from error
        headers = {}
        if profile.authorization is not None:
            headers["Authorization"] = profile.authorization.get_secret_value()
        payload = {
            "kind": evaluation_case.kind.value,
            "input": evaluation_case.input,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in evaluation_case.messages
            ],
            "expectedOutput": evaluation_case.expected_output,
        }
        timeout = httpx.Timeout(profile.timeout_seconds)
        async with httpx.AsyncClient(follow_redirects=False, timeout=timeout) as client:
            response = await client.post(str(profile.endpoint), json=payload, headers=headers)
        response.raise_for_status()
        _raise_if_cancelled(cancellation)
        return _invocation_from_http_envelope(response.json())


def _raise_if_cancelled(cancellation: asyncio.Event) -> None:
    if cancellation.is_set():
        raise asyncio.CancelledError


def _invocation_from_http_envelope(payload: object) -> TargetInvocationResult:
    if not isinstance(payload, dict):
        raise RuntimeError("HTTP target returned an invalid response envelope")
    output = payload.get("output")
    if not isinstance(output, str) or not output:
        raise RuntimeError("HTTP target response envelope requires a non-empty output")
    trace_payload = payload.get("trace")
    return TargetInvocationResult(output=output, trace=_trace_from_payload(trace_payload))


def _trace_from_payload(payload: object) -> EvaluationTrace | None:
    if payload is None:
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("steps"), list):
        raise RuntimeError("HTTP target response trace must contain a steps array")
    return EvaluationTrace(steps=tuple(_trace_step_from_payload(step) for step in payload["steps"]))


def _trace_step_from_payload(payload: object) -> TraceStep:
    if not isinstance(payload, dict):
        raise RuntimeError("HTTP target trace step must be an object")
    metadata = payload.get("metadata", {})
    if not isinstance(metadata, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in metadata.items()
    ):
        raise RuntimeError("HTTP target trace step metadata must be a string map")
    try:
        return TraceStep(
            kind=TraceStepKind(payload["kind"]),
            name=_optional_string(payload, "name"),
            input=_optional_string(payload, "input"),
            output=_optional_string(payload, "output"),
            started_at=datetime.fromisoformat(_required_string(payload, "startedAt")),
            finished_at=datetime.fromisoformat(_required_string(payload, "finishedAt")),
            metadata=metadata,
            step_id=_optional_string(payload, "id"),
            parent_id=_optional_string(payload, "parentId"),
            status=TraceStepStatus(payload.get("status", TraceStepStatus.OK.value)),
            error=_optional_string(payload, "error"),
            usage=_usage(payload.get("usage")),
            cost_usd=_optional_number(payload, "costUsd"),
            ttft_ms=_optional_integer(payload, "ttftMs"),
            tool_calls=_tool_calls(payload.get("toolCalls")),
        )
    except (KeyError, TypeError, ValueError, InvalidEvaluationTraceError) as error:
        raise RuntimeError("HTTP target trace step is invalid") from error


def _required_string(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str):
        raise ValueError(f"{key} must be a string")
    return value


def _optional_string(payload: dict[str, object], key: str) -> str | None:
    value = payload.get(key)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{key} must be a string when present")
    return value


def _optional_number(payload: dict[str, object], key: str) -> float | None:
    value = payload.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{key} must be a number when present")
    return float(value)


def _optional_integer(payload: dict[str, object], key: str) -> int | None:
    value = payload.get(key)
    if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
        raise ValueError(f"{key} must be an integer when present")
    return value


def _usage(payload: object) -> TokenUsage | None:
    if payload is None:
        return None
    if not isinstance(payload, dict):
        raise ValueError("usage must be an object")
    return TokenUsage(
        prompt_tokens=_required_integer(payload, "promptTokens"),
        completion_tokens=_required_integer(payload, "completionTokens"),
        total_tokens=_required_integer(payload, "totalTokens"),
        cached_tokens=_optional_integer(payload, "cachedTokens") or 0,
    )


def _required_integer(payload: dict[str, object], key: str) -> int:
    value = _optional_integer(payload, key)
    if value is None:
        raise ValueError(f"{key} is required")
    return value


def _tool_calls(payload: object) -> tuple[ToolCall, ...]:
    if payload is None:
        return ()
    if not isinstance(payload, list) or not all(isinstance(call, dict) for call in payload):
        raise ValueError("toolCalls must be an array of objects")
    return tuple(
        ToolCall(
            name=_required_string(call, "name"),
            arguments=_optional_string(call, "arguments"),
            call_id=_optional_string(call, "id"),
        )
        for call in payload
    )
