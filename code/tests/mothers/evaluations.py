from datetime import UTC, datetime
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResult,
    EvaluationResultErrorCode,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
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
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TokenUsage,
    ToolCall,
    TraceStep,
    TraceStepKind,
    TraceStepStatus,
)

NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)
EVALUATION_ID = UUID("00000000-0000-0000-0000-000000000001")
CASE_ID = UUID("00000000-0000-0000-0000-000000000002")
RUN_ID = UUID("00000000-0000-0000-0000-000000000003")
RESULT_ID = UUID("00000000-0000-0000-0000-000000000004")


def an_evaluation() -> Evaluation:
    return Evaluation(
        identifier=EVALUATION_ID,
        name="Order support",
        description=None,
        target=TargetConfiguration(kind=TargetKind.HTTP, profile="runtime"),
        evaluator=EvaluatorConfiguration(
            profile="judge",
            model="openai/gpt-4.1-mini",
            metric=DeepEvalMetricKind.G_EVAL,
            criteria="The answer must be accurate.",
            threshold=0.8,
        ),
        repetitions=1,
        concurrency=1,
        created_at=NOW,
        updated_at=NOW,
    )


def a_trajectory_case() -> EvaluationCase:
    return EvaluationCase(
        identifier=CASE_ID,
        evaluation_id=EVALUATION_ID,
        kind=EvaluationCaseKind.TRAJECTORY,
        input="Where is my order?",
        messages=(),
        expected_output="Order ORD-123 is dispatched.",
        expected_steps=(TrajectoryStepExpectation(TraceStepKind.TOOL, "get_order"),),
        forbidden_steps=(TrajectoryStepExpectation(TraceStepKind.AGENT, "billing"),),
        strict_order=True,
        created_at=NOW,
        updated_at=NOW,
    )


def a_run() -> EvaluationRun:
    return EvaluationRun(
        identifier=RUN_ID,
        evaluation_id=EVALUATION_ID,
        snapshot=an_evaluation(),
        status=EvaluationRunStatus.CREATED,
        created_at=NOW,
        case_snapshot=(a_trajectory_case(),),
    )


def a_trace() -> EvaluationTrace:
    return EvaluationTrace(
        steps=(
            TraceStep(
                kind=TraceStepKind.TOOL,
                name="get_order",
                input='{"orderId": "ORD-123"}',
                output='{"status": "dispatched"}',
                started_at=NOW,
                finished_at=NOW,
            ),
        )
    )


def a_result() -> EvaluationResult:
    return EvaluationResult(
        identifier=RESULT_ID,
        run_id=RUN_ID,
        case_id=CASE_ID,
        attempt=1,
        output="Order ORD-123 is dispatched.",
        score=1.0,
        passed=True,
        reasoning="The target used the expected tool.",
        created_at=NOW,
        trace=a_trace(),
        judge_trace=EvaluationTrace(
            steps=(
                TraceStep(
                    kind=TraceStepKind.MODEL,
                    name="openai/gpt-4.1-mini",
                    input='{"prompt": "Judge the answer"}',
                    output='{"score": 1}',
                    started_at=NOW,
                    finished_at=NOW,
                    metadata={"role": "judge"},
                ),
            )
        ),
    )


def an_errored_result() -> EvaluationResult:
    return EvaluationResult.errored(
        identifier=RESULT_ID,
        run_id=RUN_ID,
        case_id=CASE_ID,
        attempt=2,
        error_code=EvaluationResultErrorCode.EVALUATION_ENGINE_ERROR,
        error=TimeoutError("judge did not answer"),
        created_at=NOW,
        output="Order ORD-123 is dispatched.",
        trace=a_trace(),
    )


def an_enriched_trace() -> EvaluationTrace:
    return EvaluationTrace(
        steps=(
            TraceStep(
                kind=TraceStepKind.MODEL,
                name="gpt-4.1-mini",
                input='{"messages": []}',
                output='{"choices": []}',
                started_at=NOW,
                finished_at=NOW,
                step_id="model-1",
                status=TraceStepStatus.OK,
                usage=TokenUsage(
                    prompt_tokens=100, completion_tokens=20, total_tokens=120, cached_tokens=5
                ),
                cost_usd=0.0004,
                ttft_ms=150,
                tool_calls=(ToolCall(name="get_order", arguments='{"id": "1"}', call_id="call-1"),),
            ),
            TraceStep(
                kind=TraceStepKind.TOOL,
                name="get_order",
                input='{"id": "1"}',
                output=None,
                started_at=NOW,
                finished_at=NOW,
                step_id="model-1-tool-1",
                parent_id="model-1",
                status=TraceStepStatus.ERROR,
                error="order service timed out",
            ),
        )
    )
