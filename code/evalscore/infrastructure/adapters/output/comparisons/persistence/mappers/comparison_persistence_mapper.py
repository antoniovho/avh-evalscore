"""Translate comparison settings between domain models and persistence DTOs."""

from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline
from evalscore.domain.model.comparisons.gate_policy import GateErrorPolicy, GatePolicy
from evalscore.infrastructure.adapters.output.comparisons.persistence.dtos.comparison_dto import (
    EvaluationBaselineRecord,
    GatePolicyRecord,
)


def baseline_to_record(baseline: EvaluationBaseline) -> EvaluationBaselineRecord:
    return EvaluationBaselineRecord(
        evaluation_id=baseline.evaluation_id,
        run_id=baseline.run_id,
        updated_at=baseline.updated_at,
    )


def baseline_from_record(record: EvaluationBaselineRecord) -> EvaluationBaseline:
    return EvaluationBaseline(
        evaluation_id=record.evaluation_id,
        run_id=record.run_id,
        updated_at=record.updated_at,
    )


def gate_policy_to_record(policy: GatePolicy) -> GatePolicyRecord:
    return GatePolicyRecord(
        evaluation_id=policy.evaluation_id,
        min_pass_rate=policy.min_pass_rate,
        max_score_drop=policy.max_score_drop,
        max_cost_increase=policy.max_cost_increase,
        required_metrics=list(policy.required_metrics),
        error_policy=policy.error_policy.value,
        updated_at=policy.updated_at,
    )


def gate_policy_from_record(record: GatePolicyRecord) -> GatePolicy:
    return GatePolicy(
        evaluation_id=record.evaluation_id,
        min_pass_rate=record.min_pass_rate,
        max_score_drop=record.max_score_drop,
        max_cost_increase=record.max_cost_increase,
        required_metrics=tuple(record.required_metrics),
        error_policy=GateErrorPolicy(record.error_policy),
        updated_at=record.updated_at,
    )
