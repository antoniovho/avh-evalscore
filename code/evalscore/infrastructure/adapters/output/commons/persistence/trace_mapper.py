from collections.abc import Mapping

from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace, TraceStep, TraceStepKind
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
            )
            for step in (
                _as_mapping_value(raw_step, "trace step") for raw_step in _as_list(payload, "steps")
            )
        )
    )
