from datetime import UTC, datetime
from uuid import uuid4

from evalscore.domain.model.evaluations.evaluation import (
    DeepEvalMetricKind,
    Evaluation,
    EvaluatorConfiguration,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
    EvaluationCaseKind,
    TrajectoryStepExpectation,
)
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace, TraceStep, TraceStepKind
from evalscore.infrastructure.adapters.output.commons.persistence.trace_mapper import (
    trace_from_payload,
    trace_to_payload,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.mappers.evaluation_persistence_mapper import (  # noqa: E501
    case_from_payload,
    case_to_payload,
    evaluation_from_payload,
    evaluation_to_payload,
)

NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


class TestPersistenceMappers:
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
            evaluator=EvaluatorConfiguration(
                profile="judge",
                model="openai/gpt-4.1-mini",
                metric=DeepEvalMetricKind.ANSWER_RELEVANCY,
                criteria=None,
                threshold=0.8,
            ),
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
