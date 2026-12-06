from collections.abc import Mapping

from evalscore.domain.model.evaluations.evaluation_case import TrajectoryStepExpectation
from evalscore.domain.model.traces.evaluation_trace import TraceStepKind
from evalscore.infrastructure.adapters.output.commons.persistence.values import _as_string


def step_expectation_to_payload(step: TrajectoryStepExpectation) -> dict[str, str]:
    """Serialize one trajectory expectation for JSON persistence."""
    return {"kind": step.kind.value, "name": step.name}


def step_expectation_from_payload(payload: Mapping[str, object]) -> TrajectoryStepExpectation:
    """Deserialize one trajectory expectation from JSON persistence."""
    return TrajectoryStepExpectation(
        kind=TraceStepKind(_as_string(payload, "kind")), name=_as_string(payload, "name")
    )
