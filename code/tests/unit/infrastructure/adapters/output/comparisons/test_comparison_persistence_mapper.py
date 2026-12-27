from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline
from evalscore.domain.model.comparisons.gate_policy import GateErrorPolicy, GatePolicy
from evalscore.infrastructure.adapters.output.comparisons.persistence.mappers.comparison_persistence_mapper import (  # noqa: E501
    baseline_from_record,
    baseline_to_record,
    gate_policy_from_record,
    gate_policy_to_record,
)
from tests.mothers.evaluations import EVALUATION_ID, NOW, RUN_ID


def test_baseline_mapper_round_trip() -> None:
    baseline = EvaluationBaseline(EVALUATION_ID, RUN_ID, NOW)
    record = baseline_to_record(baseline)
    assert baseline_from_record(record) == baseline


def test_gate_policy_mapper_round_trip() -> None:
    policy = GatePolicy(EVALUATION_ID, 0.8, 0.1, 10.0, ("accuracy",), GateErrorPolicy.EXCLUDE, NOW)
    record = gate_policy_to_record(policy)
    assert record.required_metrics == ["accuracy"]
    assert gate_policy_from_record(record) == policy
