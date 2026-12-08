from typing import Any

from evalscore.domain.model.evaluations.evaluation_case import (
    TrajectoryStepExpectation,
)
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace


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
                }
                for step in trace.steps
            ]
        }

    @staticmethod
    def to_step_expectation(step: TrajectoryStepExpectation) -> dict[str, str]:
        return {"kind": step.kind.value, "name": step.name}
