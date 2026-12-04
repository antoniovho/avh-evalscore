from collections.abc import Mapping
from typing import TypedDict

from evalscore.domain.model.evaluations.evaluation import (
    DeepEvalMetricKind,
    Evaluation,
    EvaluatorConfiguration,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    ConversationMessage,
    EvaluationCase,
    EvaluationCaseKind,
    TrajectoryStepExpectation,
)
from evalscore.infrastructure.adapters.output.commons.persistence.trajectory_mapper import (
    step_expectation_from_payload,
    step_expectation_to_payload,
)
from evalscore.infrastructure.adapters.output.commons.persistence.values import (
    _as_boolean,
    _as_integer,
    _as_list,
    _as_mapping,
    _as_mapping_value,
    _as_optional_mapping,
    _as_optional_string,
    _as_string,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.dtos.evaluation_dto import (
    EvaluationCaseRecord,
    EvaluationRecord,
)


class TrajectoryFields(TypedDict):
    """Typed trajectory fields used to construct an evaluation case."""

    expected_steps: tuple[TrajectoryStepExpectation, ...]
    forbidden_steps: tuple[TrajectoryStepExpectation, ...]
    strict_order: bool


def evaluation_to_payload(evaluation: Evaluation) -> dict[str, object]:
    """Serialize an evaluation snapshot for JSON persistence."""
    return {
        "id": str(evaluation.identifier),
        "name": evaluation.name,
        "description": evaluation.description,
        "target": target_to_payload(evaluation.target),
        "evaluator": evaluator_to_payload(evaluation.evaluator),
        "repetitions": evaluation.repetitions,
        "concurrency": evaluation.concurrency,
        "created_at": evaluation.created_at.isoformat(),
        "updated_at": evaluation.updated_at.isoformat(),
    }


def case_to_payload(evaluation_case: EvaluationCase) -> dict[str, object]:
    """Serialize an immutable case snapshot for a durable evaluation run."""
    return {
        "id": str(evaluation_case.identifier),
        "evaluation_id": str(evaluation_case.evaluation_id),
        "kind": evaluation_case.kind.value,
        "input": evaluation_case.input,
        "messages": [
            {"role": message.role, "content": message.content}
            for message in evaluation_case.messages
        ],
        "expected_output": evaluation_case.expected_output,
        "trajectory": trajectory_to_payload(evaluation_case),
        "created_at": evaluation_case.created_at.isoformat(),
        "updated_at": evaluation_case.updated_at.isoformat(),
    }


def target_to_payload(target: TargetConfiguration) -> dict[str, object]:
    """Serialize target configuration without introducing secrets."""
    return {"kind": target.kind.value, "profile": target.profile, "model": target.model}


def evaluator_to_payload(evaluator: EvaluatorConfiguration) -> dict[str, object]:
    """Serialize evaluator configuration."""
    return {
        "profile": evaluator.profile,
        "model": evaluator.model,
        "threshold": evaluator.threshold,
        "criteria": evaluator.criteria,
        "metric": evaluator.metric,
    }


def evaluation_to_record(evaluation: Evaluation) -> EvaluationRecord:
    """Create a persistence DTO from an evaluation aggregate."""
    return EvaluationRecord(
        id=evaluation.identifier,
        name=evaluation.name,
        description=evaluation.description,
        target=target_to_payload(evaluation.target),
        evaluator=evaluator_to_payload(evaluation.evaluator),
        repetitions=evaluation.repetitions,
        concurrency=evaluation.concurrency,
        created_at=evaluation.created_at,
        updated_at=evaluation.updated_at,
    )


def case_to_record(evaluation_case: EvaluationCase) -> EvaluationCaseRecord:
    """Create a persistence DTO from an evaluation case."""
    return EvaluationCaseRecord(
        id=evaluation_case.identifier,
        evaluation_id=evaluation_case.evaluation_id,
        kind=evaluation_case.kind.value,
        input=evaluation_case.input,
        messages=[
            {"role": message.role, "content": message.content}
            for message in evaluation_case.messages
        ],
        expected_output=evaluation_case.expected_output,
        trajectory=trajectory_to_payload(evaluation_case),
        created_at=evaluation_case.created_at,
        updated_at=evaluation_case.updated_at,
    )


def evaluation_from_record(record: EvaluationRecord) -> Evaluation:
    """Build a domain aggregate from an evaluation record."""
    return Evaluation(
        identifier=record.id,
        name=record.name,
        description=record.description,
        target=target_from_payload(record.target),
        evaluator=evaluator_from_payload(record.evaluator),
        repetitions=record.repetitions,
        concurrency=record.concurrency,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def evaluation_from_payload(payload: Mapping[str, object]) -> Evaluation:
    """Build an evaluation snapshot from JSON persistence."""
    from datetime import datetime
    from uuid import UUID

    return Evaluation(
        identifier=UUID(_as_string(payload, "id")),
        name=_as_string(payload, "name"),
        description=_as_optional_string(payload, "description"),
        target=target_from_payload(_as_mapping(payload, "target")),
        evaluator=evaluator_from_payload(_as_mapping(payload, "evaluator")),
        repetitions=_as_integer(payload, "repetitions"),
        concurrency=_as_integer(payload, "concurrency"),
        created_at=datetime.fromisoformat(_as_string(payload, "created_at")),
        updated_at=datetime.fromisoformat(_as_string(payload, "updated_at")),
    )


def case_from_record(record: EvaluationCaseRecord) -> EvaluationCase:
    """Build a domain case from its persistence record."""
    return EvaluationCase(
        identifier=record.id,
        evaluation_id=record.evaluation_id,
        kind=EvaluationCaseKind(record.kind),
        input=record.input,
        messages=tuple(
            ConversationMessage(role=message["role"], content=message["content"])
            for message in record.messages
        ),
        expected_output=record.expected_output,
        created_at=record.created_at,
        updated_at=record.updated_at,
        **trajectory_from_payload(record.trajectory),
    )


def case_from_payload(payload: Mapping[str, object]) -> EvaluationCase:
    """Rehydrate a case captured in an immutable evaluation run snapshot."""
    from datetime import datetime
    from uuid import UUID

    messages = payload.get("messages")
    if not isinstance(messages, list):
        raise ValueError("case snapshot messages must be an array")
    return EvaluationCase(
        identifier=UUID(_as_string(payload, "id")),
        evaluation_id=UUID(_as_string(payload, "evaluation_id")),
        kind=EvaluationCaseKind(_as_string(payload, "kind")),
        input=_as_optional_string(payload, "input"),
        messages=tuple(
            ConversationMessage(
                role=_as_string(message, "role"),
                content=_as_string(message, "content"),
            )
            for message in (_as_mapping_value(message, "message") for message in messages)
        ),
        expected_output=_as_optional_string(payload, "expected_output"),
        created_at=datetime.fromisoformat(_as_string(payload, "created_at")),
        updated_at=datetime.fromisoformat(_as_string(payload, "updated_at")),
        **trajectory_from_payload(_as_optional_mapping(payload, "trajectory")),
    )


def target_from_payload(payload: Mapping[str, object]) -> TargetConfiguration:
    """Deserialize target configuration from JSON data."""
    return TargetConfiguration(
        kind=TargetKind(_as_string(payload, "kind")),
        profile=_as_string(payload, "profile"),
        model=_as_optional_string(payload, "model"),
    )


def evaluator_from_payload(payload: Mapping[str, object]) -> EvaluatorConfiguration:
    """Deserialize evaluator configuration from JSON data."""
    threshold = payload.get("threshold")
    if not isinstance(threshold, (float, int)):
        raise ValueError("evaluator threshold must be numeric")
    return EvaluatorConfiguration(
        profile=_as_string(payload, "profile"),
        model=_as_string(payload, "model"),
        threshold=float(threshold),
        criteria=_as_optional_string(payload, "criteria"),
        metric=DeepEvalMetricKind(_as_string(payload, "metric")),
    )


def trajectory_to_payload(evaluation_case: EvaluationCase) -> dict[str, object] | None:
    """Serialize trajectory constraints only for trajectory evaluation cases."""
    if evaluation_case.kind is not EvaluationCaseKind.TRAJECTORY:
        return None
    return {
        "expected_steps": [
            step_expectation_to_payload(step) for step in evaluation_case.expected_steps
        ],
        "forbidden_steps": [
            step_expectation_to_payload(step) for step in evaluation_case.forbidden_steps
        ],
        "strict_order": evaluation_case.strict_order,
    }


def trajectory_from_payload(
    payload: Mapping[str, object] | None,
) -> TrajectoryFields:
    """Rehydrate optional trajectory constraints for a case record or snapshot."""
    if payload is None:
        return {"expected_steps": (), "forbidden_steps": (), "strict_order": True}
    return {
        "expected_steps": tuple(
            step_expectation_from_payload(_as_mapping_value(step, "expected_step"))
            for step in _as_list(payload, "expected_steps")
        ),
        "forbidden_steps": tuple(
            step_expectation_from_payload(_as_mapping_value(step, "forbidden_step"))
            for step in _as_list(payload, "forbidden_steps")
        ),
        "strict_order": _as_boolean(payload, "strict_order", default=True),
    }
