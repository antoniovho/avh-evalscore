"""Immutable domain models for target invocation traces."""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from types import MappingProxyType

from evalscore.domain.model.exceptions.invalid_evaluation_trace_error import (
    InvalidEvaluationTraceError,
)

MAX_TRACE_STEPS = 1000
MAX_TOOL_CALLS_PER_STEP = 100
MAX_STEP_ID_LENGTH = 100
MAX_TOOL_CALL_FIELD_LENGTH = 255
MAX_STEP_ERROR_LENGTH = 5000
TRUNCATION_MARKER = "…[truncated]"


def bound_text(value: str | None, max_chars: int) -> tuple[str | None, bool]:
    """Return text cut to ``max_chars`` with a visible marker, and whether it was cut."""
    if value is None or len(value) <= max_chars:
        return value, False
    return value[: max(max_chars - len(TRUNCATION_MARKER), 0)] + TRUNCATION_MARKER, True


class TraceStepKind(StrEnum):
    """The operation represented by a target execution trace step."""

    MODEL = "MODEL"
    TOOL = "TOOL"
    AGENT = "AGENT"


class TraceStepStatus(StrEnum):
    """Whether a trace step succeeded."""

    OK = "OK"
    ERROR = "ERROR"


@dataclass(frozen=True)
class TokenUsage:
    """Tokens consumed by one model call."""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cached_tokens: int = 0

    def __post_init__(self) -> None:
        if (
            min(self.prompt_tokens, self.completion_tokens, self.total_tokens, self.cached_tokens)
            < 0
        ):
            raise InvalidEvaluationTraceError("token usage cannot be negative")


@dataclass(frozen=True)
class ToolCall:
    """A tool invocation requested by a model step, with JSON-encoded arguments."""

    name: str
    arguments: str | None = None
    call_id: str | None = None

    def __post_init__(self) -> None:
        if not self.name.strip() or len(self.name) > MAX_TOOL_CALL_FIELD_LENGTH:
            raise InvalidEvaluationTraceError("tool call name must be between 1 and 255 characters")
        if self.call_id is not None and not 0 < len(self.call_id) <= MAX_TOOL_CALL_FIELD_LENGTH:
            raise InvalidEvaluationTraceError(
                "tool call identifier must be between 1 and 255 characters"
            )


@dataclass(frozen=True)
class UsageTotals:
    """Totals over the model steps of one trace; cost sums the reported costs."""

    model_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cached_tokens: int = 0
    cost_usd: float | None = None

    def plus(self, other: "UsageTotals") -> "UsageTotals":
        """Add two totals; the cost stays unknown only when neither reports one."""
        costs = [cost for cost in (self.cost_usd, other.cost_usd) if cost is not None]
        return UsageTotals(
            model_calls=self.model_calls + other.model_calls,
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
            cached_tokens=self.cached_tokens + other.cached_tokens,
            cost_usd=sum(costs) if costs else None,
        )


@dataclass(frozen=True)
class TraceStep:
    """One chronologically bounded model or tool interaction in a target trace."""

    kind: TraceStepKind
    input: str | None
    output: str | None
    started_at: datetime
    finished_at: datetime
    name: str | None = None
    metadata: Mapping[str, str] = field(default_factory=dict)
    truncated: bool = False
    step_id: str | None = None
    parent_id: str | None = None
    status: TraceStepStatus = TraceStepStatus.OK
    error: str | None = None
    usage: TokenUsage | None = None
    cost_usd: float | None = None
    ttft_ms: int | None = None
    tool_calls: tuple[ToolCall, ...] = ()

    def __post_init__(self) -> None:
        if self.name is not None and not self.name.strip():
            raise InvalidEvaluationTraceError("trace step name cannot be blank")
        if self.finished_at < self.started_at:
            raise InvalidEvaluationTraceError("trace step cannot finish before it starts")
        for identifier in (self.step_id, self.parent_id):
            if identifier is not None and not 0 < len(identifier) <= MAX_STEP_ID_LENGTH:
                raise InvalidEvaluationTraceError(
                    "trace step identifiers must be between 1 and 100 characters"
                )
        if self.cost_usd is not None and self.cost_usd < 0:
            raise InvalidEvaluationTraceError("trace step cost cannot be negative")
        if self.ttft_ms is not None and self.ttft_ms < 0:
            raise InvalidEvaluationTraceError("trace step time to first token cannot be negative")
        if len(self.tool_calls) > MAX_TOOL_CALLS_PER_STEP:
            raise InvalidEvaluationTraceError(
                f"trace step cannot request more than {MAX_TOOL_CALLS_PER_STEP} tool calls"
            )
        if any(not key or not isinstance(value, str) for key, value in self.metadata.items()):
            raise InvalidEvaluationTraceError(
                "trace step metadata must contain non-empty string keys and values"
            )
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))
        # Provider errors (e.g. stack traces) are evidence, not data: keep a bounded copy.
        object.__setattr__(self, "error", bound_text(self.error, MAX_STEP_ERROR_LENGTH)[0])

    def bounded(self, max_chars: int) -> "TraceStep":
        """Return the step with its free-text fields cut to ``max_chars``, flagging any cut."""
        step_input, input_cut = bound_text(self.input, max_chars)
        step_output, output_cut = bound_text(self.output, max_chars)
        tool_calls = []
        arguments_cut = False
        for tool_call in self.tool_calls:
            arguments, cut = bound_text(tool_call.arguments, max_chars)
            arguments_cut = arguments_cut or cut
            tool_calls.append(replace(tool_call, arguments=arguments))
        if not (input_cut or output_cut or arguments_cut):
            return self
        return replace(
            self,
            input=step_input,
            output=step_output,
            tool_calls=tuple(tool_calls),
            truncated=True,
        )


@dataclass(frozen=True)
class EvaluationTrace:
    """Ordered execution evidence returned by one target invocation."""

    steps: tuple[TraceStep, ...]

    def __post_init__(self) -> None:
        if len(self.steps) > MAX_TRACE_STEPS:
            raise InvalidEvaluationTraceError(
                f"evaluation trace cannot exceed {MAX_TRACE_STEPS} steps"
            )

    def bounded(self, max_chars: int) -> "EvaluationTrace":
        """Return the trace with every step bounded to ``max_chars``."""
        return EvaluationTrace(steps=tuple(step.bounded(max_chars) for step in self.steps))

    def usage_totals(self) -> UsageTotals:
        """Aggregate token usage and reported cost over the model steps."""
        model_steps = [step for step in self.steps if step.kind is TraceStepKind.MODEL]
        usages = [step.usage for step in model_steps if step.usage is not None]
        costs = [step.cost_usd for step in model_steps if step.cost_usd is not None]
        return UsageTotals(
            model_calls=len(model_steps),
            prompt_tokens=sum(usage.prompt_tokens for usage in usages),
            completion_tokens=sum(usage.completion_tokens for usage in usages),
            total_tokens=sum(usage.total_tokens for usage in usages),
            cached_tokens=sum(usage.cached_tokens for usage in usages),
            cost_usd=sum(costs) if costs else None,
        )


@dataclass(frozen=True)
class TargetInvocationResult:
    """Normalized target output and optional provider execution trace."""

    output: str
    trace: EvaluationTrace | None = None

    def __post_init__(self) -> None:
        if not self.output.strip():
            raise InvalidEvaluationTraceError("target invocation output cannot be empty")
