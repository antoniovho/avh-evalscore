from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
    EvaluationCaseKind,
    TrajectoryStepExpectation,
)
from evalscore.domain.model.evaluations.metric_catalog import MetricKind
from evalscore.domain.model.evaluations.scorecard import MetricSpec, Scorecard
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace, TraceStep, TraceStepKind
from evalscore.infrastructure.adapters.output.commons.persistence.trace_mapper import (
    trace_from_payload,
    trace_to_payload,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.mappers.evaluation_persistence_mapper import (  # noqa: E501
    case_from_payload,
    case_from_record,
    case_to_payload,
    case_to_record,
    evaluation_from_payload,
    evaluation_to_payload,
)
from tests.mothers.evaluations import (
    a_case_details,
    a_deterministic_metric,
    a_judged_metric,
    a_scorecard,
    a_trajectory_case,
    an_agent_target,
    an_evaluation,
)

NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


class TestPersistenceMappers:
    def test_when_agent_target_is_snapshotted_expect_round_trip(self) -> None:
        evaluation = replace(an_evaluation(), target=an_agent_target())

        restored = evaluation_from_payload(evaluation_to_payload(evaluation))

        assert restored == evaluation

    def test_when_target_payload_predates_agent_fields_expect_defaults(self) -> None:
        payload = evaluation_to_payload(
            replace(
                an_evaluation(),
                target=TargetConfiguration(kind=TargetKind.LITELLM, profile="gw", model="m"),
            )
        )
        payload["target"] = {"kind": "LITELLM", "profile": "gw", "model": "m"}

        target = evaluation_from_payload(payload).target

        assert target == TargetConfiguration(kind=TargetKind.LITELLM, profile="gw", model="m")

    def test_when_domain_objects_are_snapshotted_expect_round_trip_without_secret_fields(
        self,
    ) -> None:
        evaluation = Evaluation(
            identifier=uuid4(),
            name="Runtime trace",
            description=None,
            target=TargetConfiguration(
                kind=TargetKind.AILLM_RUNTIME,
                profile="runtime",
                model="gemini-3.5-flash",
            ),
            scorecard=a_scorecard(a_judged_metric(), a_deterministic_metric()),
            repetitions=1,
            concurrency=1,
            created_at=NOW,
            updated_at=NOW,
        )
        evaluation_case = EvaluationCase(
            identifier=uuid4(),
            evaluation_id=evaluation.identifier,
            kind=EvaluationCaseKind.TRAJECTORY,
            input="Find the order",
            messages=(),
            expected_output=None,
            expected_steps=(TrajectoryStepExpectation(TraceStepKind.TOOL, "get_order"),),
            forbidden_steps=(),
            strict_order=False,
            created_at=NOW,
            updated_at=NOW,
        )
        trace = EvaluationTrace(
            steps=(
                TraceStep(
                    kind=TraceStepKind.TOOL,
                    name="get_order",
                    input='{"orderId":"ORD-123"}',
                    output='{"status":"dispatched"}',
                    started_at=NOW,
                    finished_at=NOW,
                    metadata={"profile": "runtime"},
                ),
            )
        )

        assert evaluation_from_payload(evaluation_to_payload(evaluation)) == evaluation
        assert case_from_payload(case_to_payload(evaluation_case)) == evaluation_case
        assert trace_from_payload(trace_to_payload(trace)) == trace

    def test_when_scorecard_has_no_judge_and_typed_params_expect_round_trip(self) -> None:
        evaluation = replace(
            an_evaluation(),
            scorecard=Scorecard(
                judge=None,
                metrics=(
                    MetricSpec(
                        identifier="order-id",
                        kind=MetricKind.PATTERN_MATCH,
                        threshold=0.5,
                        weight=2,
                        params={"pattern": "ORD-\\d+", "ignoreCase": True},
                    ),
                ),
            ),
        )

        restored = evaluation_from_payload(evaluation_to_payload(evaluation))

        assert restored == evaluation

    def test_when_case_has_details_expect_record_and_snapshot_round_trip(self) -> None:
        evaluation_case = replace(a_trajectory_case(), details=a_case_details())

        assert case_from_record(case_to_record(evaluation_case)) == evaluation_case
        assert case_from_payload(case_to_payload(evaluation_case)) == evaluation_case

    def test_when_snapshot_predates_case_details_expect_empty_details(self) -> None:
        payload = case_to_payload(replace(a_trajectory_case(), details=a_case_details()))
        for key in ("variables", "context", "retrieval_context", "expected_tools", "tags"):
            payload.pop(key, None)

        assert case_from_payload(payload) == a_trajectory_case()
