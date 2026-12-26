from dataclasses import replace

from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.mappers.evaluation_run_persistence_mapper import (  # noqa: E501
    metric_result_from_payload,
    metric_result_to_payload,
)
from tests.mothers.evaluations import a_decision_audit_entry, a_metric_result


class TestMetricResultPayload:
    def test_when_metric_has_decision_audit_expect_round_trip(self) -> None:
        metric = replace(a_metric_result(), decision_audit=(a_decision_audit_entry(),))

        restored = metric_result_from_payload(metric_result_to_payload(metric))

        assert restored == metric

    def test_when_payload_predates_decision_audit_expect_empty_audit(self) -> None:
        payload = metric_result_to_payload(a_metric_result())
        del payload["decision_audit"]

        restored = metric_result_from_payload(payload)

        assert restored.decision_audit == ()
