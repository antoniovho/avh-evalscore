from collections.abc import Mapping

from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResult,
    EvaluationResultErrorCode,
    TrajectoryCheck,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)
from evalscore.infrastructure.adapters.output.commons.persistence.trace_mapper import (
    trace_from_payload,
    trace_to_payload,
)
from evalscore.infrastructure.adapters.output.commons.persistence.trajectory_mapper import (
    step_expectation_from_payload,
    step_expectation_to_payload,
)
from evalscore.infrastructure.adapters.output.commons.persistence.values import (
    _as_boolean,
    _as_list,
    _as_mapping,
    _as_mapping_value,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.dtos.evaluation_run_dto import (  # noqa: E501
    EvaluationResultRecord,
    EvaluationRunRecord,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.mappers.evaluation_persistence_mapper import (  # noqa: E501
    case_from_payload,
    case_to_payload,
    evaluation_from_payload,
    evaluation_to_payload,
)


def run_from_record(record: EvaluationRunRecord) -> EvaluationRun:
    """Build a domain run from its durable persistence record."""
    snapshot = record.snapshot
    evaluation_snapshot = _evaluation_snapshot_from_run_payload(snapshot)
    case_snapshot = _case_snapshot_from_run_payload(snapshot)
    return EvaluationRun(
        identifier=record.id,
        evaluation_id=record.evaluation_id,
        snapshot=evaluation_from_payload(evaluation_snapshot),
        status=EvaluationRunStatus(record.status),
        created_at=record.created_at,
        started_at=record.started_at,
        finished_at=record.finished_at,
        error=record.error,
        case_snapshot=case_snapshot,
    )


def result_from_record(record: EvaluationResultRecord) -> EvaluationResult:
    """Build a domain result from its immutable persistence record."""
    return EvaluationResult(
        identifier=record.id,
        run_id=record.run_id,
        case_id=record.case_id,
        attempt=record.attempt,
        output=record.output,
        score=record.score,
        passed=record.passed,
        reasoning=record.reasoning,
        created_at=record.created_at,
        trace=trace_from_payload(record.trace),
        judge_trace=trace_from_payload(record.judge_trace),
        trajectory_check=trajectory_check_from_payload(record.trajectory_check),
        error_code=(
            EvaluationResultErrorCode(record.error_code) if record.error_code is not None else None
        ),
        error_message=record.error_message,
        output_truncated=record.output_truncated,
    )


def run_to_record(evaluation_run: EvaluationRun) -> EvaluationRunRecord:
    """Create a persistence DTO from a durable evaluation run."""
    return EvaluationRunRecord(
        id=evaluation_run.identifier,
        evaluation_id=evaluation_run.evaluation_id,
        snapshot={
            "evaluation": evaluation_to_payload(evaluation_run.snapshot),
            "cases": [case_to_payload(case) for case in evaluation_run.case_snapshot],
        },
        status=evaluation_run.status.value,
        created_at=evaluation_run.created_at,
        started_at=evaluation_run.started_at,
        finished_at=evaluation_run.finished_at,
        error=evaluation_run.error,
        updated_at=(
            evaluation_run.finished_at or evaluation_run.started_at or evaluation_run.created_at
        ),
    )


def result_to_record(result: EvaluationResult) -> EvaluationResultRecord:
    """Create a persistence DTO from immutable evaluation evidence."""
    return EvaluationResultRecord(
        id=result.identifier,
        run_id=result.run_id,
        case_id=result.case_id,
        attempt=result.attempt,
        output=result.output,
        output_truncated=result.output_truncated,
        status=result.status.value,
        score=result.score,
        passed=result.passed,
        reasoning=result.reasoning,
        error_code=result.error_code.value if result.error_code is not None else None,
        error_message=result.error_message,
        trace=trace_to_payload(result.trace),
        judge_trace=trace_to_payload(result.judge_trace),
        trajectory_check=trajectory_check_to_payload(result.trajectory_check),
        created_at=result.created_at,
        updated_at=result.created_at,
    )


def trajectory_check_to_payload(
    trajectory_check: TrajectoryCheck | None,
) -> dict[str, object] | None:
    """Serialize deterministic trajectory validation evidence for a result."""
    if trajectory_check is None:
        return None
    return {
        "trace_available": trajectory_check.trace_available,
        "passed": trajectory_check.passed,
        "missing_expected_steps": [
            step_expectation_to_payload(step) for step in trajectory_check.missing_expected_steps
        ],
        "encountered_forbidden_steps": [
            step_expectation_to_payload(step)
            for step in trajectory_check.encountered_forbidden_steps
        ],
    }


def trajectory_check_from_payload(payload: Mapping[str, object] | None) -> TrajectoryCheck | None:
    """Rehydrate deterministic trajectory validation evidence for a result."""
    if payload is None:
        return None
    return TrajectoryCheck(
        trace_available=_as_boolean(payload, "trace_available"),
        passed=_as_boolean(payload, "passed"),
        missing_expected_steps=tuple(
            step_expectation_from_payload(_as_mapping_value(step, "missing_expected_step"))
            for step in _as_list(payload, "missing_expected_steps")
        ),
        encountered_forbidden_steps=tuple(
            step_expectation_from_payload(_as_mapping_value(step, "encountered_forbidden_step"))
            for step in _as_list(payload, "encountered_forbidden_steps")
        ),
    )


def _evaluation_snapshot_from_run_payload(payload: Mapping[str, object]) -> Mapping[str, object]:
    if "evaluation" not in payload:
        return payload
    return _as_mapping(payload, "evaluation")


def _case_snapshot_from_run_payload(
    payload: Mapping[str, object],
) -> tuple[EvaluationCase, ...]:
    if "cases" not in payload:
        return ()
    return tuple(
        case_from_payload(_as_mapping_value(case, "case")) for case in _as_list(payload, "cases")
    )
