from collections.abc import Mapping
from uuid import UUID

from evalscore.domain.model.evaluation_runs.decision_audit import (
    DecisionAuditEntry,
    DecisionVerdict,
)
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationMetricResult,
    EvaluationResult,
    EvaluationResultErrorCode,
    MetricResultErrorCode,
    TrajectoryCheck,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)
from evalscore.domain.model.evaluations.metric_catalog import MetricKind
from evalscore.domain.model.traces.imported_trace import TraceRunInput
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
    _as_optional_mapping,
    _as_optional_string,
    _as_string,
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
from evalscore.infrastructure.adapters.output.prompts.persistence.mappers.prompt_reference_mapper import (  # noqa: E501
    prompt_snapshot_from_payload,
    prompt_snapshot_to_payload,
)


def run_from_record(record: EvaluationRunRecord) -> EvaluationRun:
    """Build a domain run from its durable persistence record."""
    snapshot = record.snapshot
    evaluation_snapshot = _evaluation_snapshot_from_run_payload(snapshot)
    case_snapshot = _case_snapshot_from_run_payload(snapshot)
    prompt_snapshot = _as_optional_mapping(snapshot, "prompt") if "evaluation" in snapshot else None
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
        prompt_snapshot=(
            prompt_snapshot_from_payload(prompt_snapshot) if prompt_snapshot is not None else None
        ),
        trace_inputs=tuple(
            _trace_input_from_payload(item) for item in snapshot.get("trace_inputs", [])
        ),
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
        metric_scores=tuple(
            metric_result_from_payload(_as_mapping_value(metric, "metric_score"))
            for metric in record.metric_scores
        ),
        created_at=record.created_at,
        trace=trace_from_payload(record.trace),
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
            "trace_inputs": [
                {
                    "case_id": str(item.case_id),
                    "trace_id": str(item.imported_trace_id),
                    "output": item.output,
                    "trace": trace_to_payload(item.trace),
                }
                for item in evaluation_run.trace_inputs
            ],
            "evaluation": evaluation_to_payload(evaluation_run.snapshot),
            "cases": [case_to_payload(case) for case in evaluation_run.case_snapshot],
            "prompt": (
                prompt_snapshot_to_payload(evaluation_run.prompt_snapshot)
                if evaluation_run.prompt_snapshot is not None
                else None
            ),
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


def _trace_input_from_payload(payload: dict) -> TraceRunInput:
    trace = trace_from_payload(payload["trace"])
    if trace is None:
        raise ValueError("persisted trace run input is missing its evidence")
    return TraceRunInput(
        UUID(payload["case_id"]),
        UUID(payload["trace_id"]),
        payload["output"],
        trace,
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
        metric_scores=[metric_result_to_payload(metric) for metric in result.metric_scores],
        trajectory_check=trajectory_check_to_payload(result.trajectory_check),
        created_at=result.created_at,
        updated_at=result.created_at,
    )


def metric_result_to_payload(metric: EvaluationMetricResult) -> dict[str, object]:
    """Serialize one metric outcome with its full judge evidence."""
    return {
        "id": metric.metric_id,
        "kind": metric.kind.value,
        "score": metric.score,
        "passed": metric.passed,
        "reasoning": metric.reasoning,
        "judge_trace": trace_to_payload(metric.judge_trace),
        "error_code": metric.error_code.value if metric.error_code is not None else None,
        "error_message": metric.error_message,
        "decision_audit": [_audit_entry_to_payload(entry) for entry in metric.decision_audit],
    }


def metric_result_from_payload(payload: Mapping[str, object]) -> EvaluationMetricResult:
    """Rehydrate one metric outcome of a result."""
    score = payload.get("score")
    if score is not None and (isinstance(score, bool) or not isinstance(score, (float, int))):
        raise ValueError("metric score must be numeric")
    passed = payload.get("passed")
    if passed is not None and not isinstance(passed, bool):
        raise ValueError("metric passed must be boolean")
    error_code = _as_optional_string(payload, "error_code")
    return EvaluationMetricResult(
        metric_id=_as_string(payload, "id"),
        kind=MetricKind(_as_string(payload, "kind")),
        score=float(score) if score is not None else None,
        passed=passed,
        reasoning=_as_optional_string(payload, "reasoning"),
        judge_trace=trace_from_payload(_as_optional_mapping(payload, "judge_trace")),
        error_code=MetricResultErrorCode(error_code) if error_code is not None else None,
        error_message=_as_optional_string(payload, "error_message"),
        # Results stored before decision audits existed have no such key.
        decision_audit=tuple(
            _audit_entry_from_payload(_as_mapping_value(entry, "decision_audit entry"))
            for entry in _as_list(payload, "decision_audit")
        )
        if "decision_audit" in payload
        else (),
    )


def _audit_entry_to_payload(entry: DecisionAuditEntry) -> dict[str, object]:
    return {
        "step_id": entry.step_id,
        "available_tools": list(entry.available_tools),
        "chosen_action": entry.chosen_action,
        "verdict": entry.verdict.value,
        "better_alternative": entry.better_alternative,
        "reason": entry.reason,
    }


def _audit_entry_from_payload(payload: Mapping[str, object]) -> DecisionAuditEntry:
    return DecisionAuditEntry(
        step_id=_as_string(payload, "step_id"),
        available_tools=tuple(str(tool) for tool in _as_list(payload, "available_tools")),
        chosen_action=_as_string(payload, "chosen_action"),
        verdict=DecisionVerdict(_as_string(payload, "verdict")),
        better_alternative=_as_optional_string(payload, "better_alternative"),
        reason=_as_string(payload, "reason"),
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
