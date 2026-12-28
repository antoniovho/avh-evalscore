"""Normalize external chat evidence without retaining arbitrary provider metadata."""

import json
import math
from collections import defaultdict
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid5

from avh_evalscore_server.models.evaluation_trace import EvaluationTrace as ApiTrace

from evalscore.application.commands.traces import ImportTracesCommand
from evalscore.domain.model.exceptions.invalid_evaluation_trace_error import (
    InvalidEvaluationTraceError,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TokenUsage,
    ToolCall,
    TraceStep,
    TraceStepKind,
    TraceStepStatus,
)
from evalscore.domain.model.traces.imported_trace import ImportedTrace
from evalscore.infrastructure.adapters.input.rest.traces.trace_mapper import TraceRestMapper


def _json_value(value):
    return json.loads(value) if isinstance(value, str) else value


def _text(value) -> str | None:
    if value is None or isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _time(value) -> datetime:
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError("timestamps must be finite Unix seconds")
    return datetime.fromtimestamp(value, UTC)


def _logging_step(event: dict) -> TraceStep:
    response = _json_value(event.get("response")) or {}
    if not isinstance(response, dict):
        raise ValueError("only chat completion response objects are supported")
    choices = response.get("choices") or []
    message = choices[0].get("message", {}) if choices else {}
    failed = event["status"] == "failure"
    if not failed and not message:
        raise ValueError("successful events require a chat completion response")
    usage = None
    if all(key in event for key in ("prompt_tokens", "completion_tokens", "total_tokens")):
        usage = TokenUsage(
            event["prompt_tokens"], event["completion_tokens"], event["total_tokens"]
        )
    started, finished = _time(event["startTime"]), _time(event["endTime"])
    first = event.get("completionStartTime")
    return TraceStep(
        kind=TraceStepKind.MODEL,
        name=event.get("model") or None,
        input=_text(_json_value(event.get("messages"))),
        output=_text(message.get("content")),
        started_at=started,
        finished_at=finished,
        step_id=event["id"],
        status=TraceStepStatus.ERROR if failed else TraceStepStatus.OK,
        error=event.get("error_str") if failed else None,
        usage=usage,
        cost_usd=event.get("response_cost"),
        ttft_ms=max(0, round((_time(first) - started).total_seconds() * 1000)) if first else None,
        tool_calls=tuple(
            ToolCall(
                call["function"]["name"], _text(call["function"].get("arguments")), call.get("id")
            )
            for call in message.get("tool_calls") or []
        ),
    )


def _normalized_trace(value: dict) -> EvaluationTrace:
    api = ApiTrace.model_validate(value)
    return EvaluationTrace(
        tuple(
            TraceStep(
                kind=TraceStepKind(s.kind),
                name=s.name,
                input=s.input,
                output=s.output,
                started_at=s.started_at,
                finished_at=s.finished_at,
                step_id=s.id,
                parent_id=s.parent_id,
                status=TraceStepStatus(s.status or "OK"),
                error=s.error,
                metadata=s.metadata or {},
                truncated=s.truncated or False,
                cost_usd=s.cost_usd,
                ttft_ms=s.ttft_ms,
                usage=TokenUsage(
                    s.usage.prompt_tokens,
                    s.usage.completion_tokens,
                    s.usage.total_tokens,
                    s.usage.cached_tokens or 0,
                )
                if s.usage
                else None,
                tool_calls=tuple(ToolCall(t.name, t.arguments, t.id) for t in s.tool_calls or []),
            )
            for s in api.steps
        )
    )


def _imported(
    trace_id: str, session_id: str | None, output: str, steps: tuple[TraceStep, ...], now: datetime
) -> ImportedTrace:
    ids = [step.step_id for step in steps if step.step_id is not None]
    if len(set(ids)) != len(ids):
        raise ValidationError("trace step identifiers must be unique within a group")
    if any(s.started_at.utcoffset() is None or s.finished_at.utcoffset() is None for s in steps):
        raise ValidationError("trace timestamps must include a timezone")
    trace = EvaluationTrace(steps)
    canonical = json.dumps(
        {
            "traceId": trace_id,
            "sessionId": session_id,
            "output": output,
            "trace": TraceRestMapper.to_trace(trace),
        },
        sort_keys=True,
        allow_nan=False,
    )
    identifier = uuid5(NAMESPACE_URL, "evalscore:imported-trace:" + canonical)
    return ImportedTrace(identifier, trace_id, session_id, output, trace, now)


def _logging_groups(events: list[dict], now: datetime) -> tuple[ImportedTrace, ...]:
    groups = defaultdict(list)
    for event in events:
        group = event.get("trace_id") or event.get("session_id") or event["id"]
        groups[(group, event.get("session_id") or None)].append(_logging_step(event))
    traces = []
    for (trace_id, session_id), values in groups.items():
        steps = tuple(sorted(values, key=lambda s: (s.started_at, s.finished_at, s.step_id or "")))
        # A final tool call must not turn an earlier intermediate answer into the final output.
        output = steps[-1].output or ""
        traces.append(_imported(trace_id, session_id, output, steps, now))
    return tuple(traces)


class ImportedTraceRestMapper:
    @staticmethod
    def to_command(payload, now: datetime) -> ImportTracesCommand:
        try:
            if isinstance(payload, list):
                if not 1 <= len(payload) <= 100:
                    raise ValueError("batch size must be 1–100")
                traces = _logging_groups(payload, now)
            else:
                trace = _normalized_trace(payload["trace"])
                traces = (
                    _imported(
                        payload["traceId"],
                        payload.get("sessionId"),
                        payload["output"],
                        trace.steps,
                        now,
                    ),
                )
            return ImportTracesCommand(traces)
        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            OverflowError,
            AttributeError,
            InvalidEvaluationTraceError,
        ) as error:
            raise ValidationError("invalid imported trace evidence") from error

    @staticmethod
    def to_trace(trace: ImportedTrace) -> dict:
        return {
            "id": str(trace.identifier),
            "traceId": trace.trace_id,
            "sessionId": trace.session_id,
            "output": trace.output,
            "trace": TraceRestMapper.to_trace(trace.trace),
            "createdAt": trace.created_at.isoformat(),
        }
