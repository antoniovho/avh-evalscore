from typing import Any

from evalscore.domain.model.evaluations.evaluation_case import (
    TrajectoryStepExpectation,
)
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TokenUsage,
    UsageTotals,
)


class TraceRestMapper:
    """Map REST values for trace."""

    @staticmethod
    def to_trace(trace: EvaluationTrace) -> dict[str, list[dict[str, Any]]]:
        return {
            "steps": [
                {
                    "kind": step.kind.value,
                    "name": step.name,
                    "input": step.input,
                    "output": step.output,
                    "startedAt": step.started_at.isoformat(),
                    "finishedAt": step.finished_at.isoformat(),
                    "metadata": dict(step.metadata),
                    "truncated": step.truncated,
                    "id": step.step_id,
                    "parentId": step.parent_id,
                    "status": step.status.value,
                    "error": step.error,
                    "costUsd": step.cost_usd,
                    "ttftMs": step.ttft_ms,
                    **({"usage": _usage(step.usage)} if step.usage is not None else {}),
                    **(
                        {
                            "toolCalls": [
                                {"id": call.call_id, "name": call.name, "arguments": call.arguments}
                                for call in step.tool_calls
                            ]
                        }
                        if step.tool_calls
                        else {}
                    ),
                }
                for step in trace.steps
            ]
        }

    @staticmethod
    def to_step_expectation(step: TrajectoryStepExpectation) -> dict[str, str]:
        return {"kind": step.kind.value, "name": step.name}

    @staticmethod
    def to_usage_totals(totals: UsageTotals) -> dict[str, Any]:
        return {
            "modelCalls": totals.model_calls,
            "promptTokens": totals.prompt_tokens,
            "completionTokens": totals.completion_tokens,
            "totalTokens": totals.total_tokens,
            "cachedTokens": totals.cached_tokens,
            "costUsd": totals.cost_usd,
        }


def _usage(usage: TokenUsage) -> dict[str, int]:
    return {
        "promptTokens": usage.prompt_tokens,
        "completionTokens": usage.completion_tokens,
        "totalTokens": usage.total_tokens,
        "cachedTokens": usage.cached_tokens,
    }
