from datetime import UTC, datetime
from uuid import UUID

from evalscore.domain.model.evaluation_runs.decision_audit import (
    DecisionAuditEntry,
    DecisionVerdict,
)
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationMetricResult,
    EvaluationResult,
    EvaluationResultErrorCode,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.evaluations.agent_toolset import (
    AgentToolset,
    ModelParameters,
    SimulatedTool,
    SimulatedToolResponse,
)
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
    EvaluationCaseDetails,
    EvaluationCaseKind,
    ExpectedTool,
    TrajectoryStepExpectation,
)
from evalscore.domain.model.evaluations.metric_catalog import MetricKind
from evalscore.domain.model.evaluations.scorecard import (
    JudgeConfiguration,
    MetricSpec,
    Scorecard,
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


def a_judged_metric(identifier: str = "accuracy") -> MetricSpec:
    return MetricSpec(
        identifier=identifier,
        kind=MetricKind.G_EVAL,
        threshold=0.8,
        weight=1.0,
        params={"criteria": "The answer must be accurate."},
    )


def a_deterministic_metric(identifier: str = "exact") -> MetricSpec:
    return MetricSpec(identifier=identifier, kind=MetricKind.EXACT_MATCH, threshold=1.0, weight=1.0)


def a_judge() -> JudgeConfiguration:
    return JudgeConfiguration(profile="judge", model="openai/gpt-4.1-mini")


def a_scorecard(*metrics: MetricSpec, judge: JudgeConfiguration | None = None) -> Scorecard:
    chosen = metrics or (a_judged_metric(),)
    needs_judge = any(metric.requires_judge for metric in chosen)
    return Scorecard(judge=judge or (a_judge() if needs_judge else None), metrics=chosen)


def an_agent_target(*tools: SimulatedTool, max_agent_turns: int = 3) -> TargetConfiguration:
    return TargetConfiguration(
        kind=TargetKind.LITELLM,
        profile="gw",
        model="openai/gpt-4.1-mini",
        parameters=ModelParameters(temperature=0, max_tokens=256, top_p=1, seed=42),
        toolset=AgentToolset(
            tools=tools
            or (
                SimulatedTool(
                    name="get_order",
                    description="Returns the status of an order.",
                    parameters={
                        "type": "object",
                        "properties": {"orderId": {"type": "string"}},
                        "required": ["orderId"],
                    },
                    responses=(
                        SimulatedToolResponse(
                            arguments={"orderId": "A-1"}, output='{"status":"SHIPPED"}'
                        ),
                    ),
                    default_output='{"error":"order not found"}',
                ),
            )
        ),
        max_agent_turns=max_agent_turns,
    )


def an_evaluation() -> Evaluation:
    return Evaluation(
        identifier=EVALUATION_ID,
        name="Order support",
        description=None,
        target=TargetConfiguration(kind=TargetKind.HTTP, profile="runtime"),
        scorecard=a_scorecard(),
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


def a_case_details() -> EvaluationCaseDetails:
    return EvaluationCaseDetails(
        variables={"customerName": "Ada", "limits": {"items": 3}},
        context=("Orders ship within 24 hours.",),
        retrieval_context=("ORD-123 left the warehouse on Monday.",),
        expected_tools=(
            ExpectedTool(name="get_order", arguments={"orderId": "ORD-123"}),
            ExpectedTool(name="notify_customer"),
        ),
        tags=("orders", "regression"),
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


def a_judge_trace() -> EvaluationTrace:
    return EvaluationTrace(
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
    )


def a_metric_result() -> EvaluationMetricResult:
    return EvaluationMetricResult(
        metric_id="accuracy",
        kind=MetricKind.G_EVAL,
        score=1.0,
        passed=True,
        reasoning="The target used the expected tool.",
        judge_trace=a_judge_trace(),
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
        reasoning="All configured metrics met their thresholds.",
        metric_scores=(a_metric_result(),),
        created_at=NOW,
        trace=a_trace(),
    )


def an_errored_result() -> EvaluationResult:
    return EvaluationResult.errored(
        identifier=RESULT_ID,
        run_id=RUN_ID,
        case_id=CASE_ID,
        attempt=2,
        scorecard=a_scorecard(),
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


def an_agent_trace() -> EvaluationTrace:
    """Trace shaped like the LiteLLM agent loop: one tool round trip and a final answer."""
    return EvaluationTrace(
        steps=(
            TraceStep(
                kind=TraceStepKind.AGENT,
                name="agent",
                input="Where is ORD-123?",
                output="ORD-123 is dispatched.",
                started_at=NOW,
                finished_at=NOW,
                step_id="agent",
            ),
            TraceStep(
                kind=TraceStepKind.MODEL,
                name="model-1",
                input='{"messages": []}',
                output='{"choices": [{"message": {"content": null}}]}',
                started_at=NOW,
                finished_at=NOW,
                step_id="model-1",
                parent_id="agent",
                tool_calls=(
                    ToolCall(name="get_order", arguments='{"orderId": "ORD-123"}', call_id="c1"),
                ),
            ),
            TraceStep(
                kind=TraceStepKind.TOOL,
                name="get_order",
                input='{"orderId": "ORD-123"}',
                output='{"status": "dispatched"}',
                started_at=NOW,
                finished_at=NOW,
                step_id="tool-1",
                parent_id="agent",
            ),
            TraceStep(
                kind=TraceStepKind.MODEL,
                name="model-2",
                input='{"messages": []}',
                output='{"choices": [{"message": {"content": "ORD-123 is dispatched."}}]}',
                started_at=NOW,
                finished_at=NOW,
                step_id="model-2",
                parent_id="agent",
            ),
        )
    )


def a_decision_audit_entry(
    verdict: DecisionVerdict = DecisionVerdict.SUBOPTIMAL,
) -> DecisionAuditEntry:
    return DecisionAuditEntry(
        step_id="model-1",
        available_tools=("get_order", "cancel_order"),
        chosen_action='cancel_order({"orderId": "ORD-123"})',
        verdict=verdict,
        reason="The order status was needed first.",
        better_alternative='get_order({"orderId": "ORD-123"})',
    )
