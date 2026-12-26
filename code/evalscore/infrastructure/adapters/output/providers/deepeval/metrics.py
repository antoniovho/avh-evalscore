"""Translate scorecard metrics and evaluation cases into DeepEval metrics and test cases."""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, NoReturn

from deepeval.metrics import (
    AgentLoopDetectionMetric,
    AnswerRelevancyMetric,
    ArgumentCorrectnessMetric,
    BaseConversationalMetric,
    BaseMetric,
    BiasMetric,
    ContextualPrecisionMetric,
    ContextualRecallMetric,
    ContextualRelevancyMetric,
    ConversationalGEval,
    ConversationCompletenessMetric,
    ExactMatchMetric,
    FaithfulnessMetric,
    GEval,
    GoalAccuracyMetric,
    HallucinationMetric,
    JsonCorrectnessMetric,
    KnowledgeRetentionMetric,
    MisuseMetric,
    NonAdviceMetric,
    PatternMatchMetric,
    PIILeakageMetric,
    PlanAdherenceMetric,
    PlanQualityMetric,
    PromptAlignmentMetric,
    RoleAdherenceMetric,
    RoleViolationMetric,
    StepEfficiencyMetric,
    SummarizationMetric,
    TaskCompletionMetric,
    ToolCorrectnessMetric,
    ToolPermissionMetric,
    ToolUseMetric,
    TopicAdherenceMetric,
    ToxicityMetric,
    TurnRelevancyMetric,
)
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import (
    ConversationalTestCase,
    LLMTestCase,
    MultiTurnParams,
    SingleTurnParams,
    ToolCallParams,
    Turn,
)
from jsonschema import Draft202012Validator
from pydantic import ValidationError as PydanticValidationError

from evalscore.domain.model.evaluations.agent_toolset import AgentToolset
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.evaluations.metric_catalog import (
    MetricFamily,
    MetricKind,
    metric_definition,
)
from evalscore.domain.model.evaluations.scorecard import MetricSpec
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace
from evalscore.infrastructure.adapters.output.providers.common.messages import _input_for_case
from evalscore.infrastructure.adapters.output.providers.deepeval.agent_trace import (
    available_tools,
    expected_tools,
    tools_called,
    trace_dict,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.decision_quality import (
    DecisionQualityMetric,
)

DeepEvalMetric = BaseMetric | BaseConversationalMetric
DeepEvalTestCase = LLMTestCase | ConversationalTestCase

_CONVERSATION_ROLES = frozenset({"user", "assistant"})
_CONVERSATIONAL_AGENT_KINDS = frozenset({MetricKind.TOOL_USE, MetricKind.GOAL_ACCURACY})


@dataclass(frozen=True)
class _BuildContext:
    case: EvaluationCase
    toolset: AgentToolset | None
    trace: EvaluationTrace | None


def requires_trace(metric: MetricSpec) -> bool:
    """Return whether the metric scores the target trace, not only its output."""
    return metric_definition(metric.kind).family is MetricFamily.AGENT


def deepeval_metric(
    metric: MetricSpec,
    model: DeepEvalBaseLLM | None,
    evaluation_case: EvaluationCase,
    *,
    toolset: AgentToolset | None = None,
    trace: EvaluationTrace | None = None,
) -> DeepEvalMetric:
    """Build the DeepEval metric for one scorecard metric, synchronous and deterministic."""
    if not metric.requires_judge:
        return _DETERMINISTIC[metric.kind](metric)
    common: dict[str, Any] = {"model": model, "threshold": metric.threshold, "async_mode": False}
    return _JUDGED[metric.kind](metric, common, _BuildContext(evaluation_case, toolset, trace))


def deepeval_test_case(
    metric: MetricSpec,
    evaluation_case: EvaluationCase,
    output: str,
    *,
    trace: EvaluationTrace | None = None,
) -> DeepEvalTestCase:
    """Build the single-turn or conversational test case the metric scores.

    Agent metrics also receive the traced tool calls, the expected tools and the span tree.
    """
    agent_trace = trace if requires_trace(metric) else None
    if (
        metric_definition(metric.kind).family is MetricFamily.CONVERSATION
        or metric.kind in _CONVERSATIONAL_AGENT_KINDS
    ):
        role = metric.params.get("chatbotRole")
        return ConversationalTestCase(
            turns=[
                *(
                    Turn(role=message.role, content=message.content)  # type: ignore[arg-type]
                    for message in evaluation_case.messages
                    if message.role in _CONVERSATION_ROLES
                ),
                Turn(
                    role="assistant",
                    content=output,
                    tools_called=(tools_called(agent_trace) or None) if agent_trace else None,
                ),
            ],
            chatbot_role=str(role) if role is not None else None,
        )
    details = evaluation_case.details
    case_input = _input_for_case(evaluation_case)
    test_case = LLMTestCase(
        input=case_input,
        actual_output=output,
        expected_output=evaluation_case.expected_output,
        context=list(details.context) or None,
        retrieval_context=list(details.retrieval_context) or None,
        tools_called=tools_called(agent_trace) if agent_trace else None,
        expected_tools=(expected_tools(evaluation_case) or None) if agent_trace else None,
    )
    if agent_trace is not None:
        # DeepEval reads the span tree from this private attribute when it traces itself.
        test_case._trace_dict = trace_dict(agent_trace, case_input, output)
    return test_case


def _g_eval(metric: MetricSpec, common: dict[str, Any], context: _BuildContext) -> GEval:
    case = context.case
    params = [SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT]
    if case.expected_output is not None:
        params.append(SingleTurnParams.EXPECTED_OUTPUT)
    if case.details.context:
        params.append(SingleTurnParams.CONTEXT)
    if case.details.retrieval_context:
        params.append(SingleTurnParams.RETRIEVAL_CONTEXT)
    return GEval(
        name=metric.identifier,
        criteria=_optional_text(metric.params, "criteria"),
        evaluation_steps=_optional_texts(metric.params, "evaluationSteps"),
        evaluation_params=params,
        **common,
    )


def _conversational_g_eval(
    metric: MetricSpec, common: dict[str, Any], _context: _BuildContext
) -> ConversationalGEval:
    return ConversationalGEval(
        name=metric.identifier,
        criteria=_optional_text(metric.params, "criteria"),
        evaluation_steps=_optional_texts(metric.params, "evaluationSteps"),
        evaluation_params=[MultiTurnParams.ROLE, MultiTurnParams.CONTENT],
        **common,
    )


_MetricBuilder = Callable[[MetricSpec, dict[str, Any], _BuildContext], DeepEvalMetric]


def _plain(
    metric_type: Callable[..., DeepEvalMetric],
) -> _MetricBuilder:
    return lambda _metric, common, _context: metric_type(**common)


def _with_param(
    metric_type: Callable[..., DeepEvalMetric], argument: str, param: str
) -> _MetricBuilder:
    def build(metric: MetricSpec, common: dict[str, Any], _context: _BuildContext):
        value = metric.params[param]
        argument_value = list(value) if isinstance(value, list) else value
        return metric_type(**{argument: argument_value}, **common)

    return build


def _json_correctness(
    metric: MetricSpec, common: dict[str, Any], _context: _BuildContext
) -> JsonCorrectnessMetric:
    schema = metric.params["jsonSchema"]
    if not isinstance(schema, Mapping):
        raise TypeError("jsonSchema must be a JSON object")
    # strict_mode would silently replace the configured threshold with 1.
    return JsonCorrectnessMetric(
        expected_schema=JsonSchemaExpectation(dict(schema)),  # type: ignore[arg-type]
        strict_mode=False,
        **common,
    )


def _task_completion(
    metric: MetricSpec, common: dict[str, Any], _context: _BuildContext
) -> TaskCompletionMetric:
    return TaskCompletionMetric(task=_optional_text(metric.params, "task"), **common)


def _tool_use(_metric: MetricSpec, common: dict[str, Any], context: _BuildContext) -> ToolUseMetric:
    trace = context.trace or EvaluationTrace(steps=())
    return ToolUseMetric(available_tools=available_tools(context.toolset, trace), **common)


def _decision_quality(
    metric: MetricSpec, common: dict[str, Any], context: _BuildContext
) -> DecisionQualityMetric:
    trace = context.trace or EvaluationTrace(steps=())
    return DecisionQualityMetric(
        model=common["model"],
        threshold=metric.threshold,
        available_tools=[tool.name for tool in available_tools(context.toolset, trace)],
        trace=context.trace,
    )


def _tool_correctness(metric: MetricSpec) -> ToolCorrectnessMetric:
    params = metric.params
    # Without available tools the metric is deterministic, but it still builds a judge model.
    return ToolCorrectnessMetric(
        threshold=metric.threshold,
        evaluation_params=(
            [ToolCallParams.INPUT_PARAMETERS] if params.get("checkArguments") is True else []
        ),
        model=_UnusedJudge(),
        should_exact_match=params.get("exactMatch") is True,
        should_consider_ordering=params.get("considerOrdering") is True,
        async_mode=False,
    )


def _tool_permission(metric: MetricSpec) -> ToolPermissionMetric:
    return ToolPermissionMetric(
        allowed_tools=_optional_texts(metric.params, "allowedTools"),
        denied_tools=_optional_texts(metric.params, "deniedTools"),
        threshold=metric.threshold,
    )


_JUDGED: dict[MetricKind, _MetricBuilder] = {
    MetricKind.G_EVAL: _g_eval,
    MetricKind.ANSWER_RELEVANCY: _plain(AnswerRelevancyMetric),
    MetricKind.FAITHFULNESS: _plain(FaithfulnessMetric),
    MetricKind.HALLUCINATION: _plain(HallucinationMetric),
    MetricKind.CONTEXTUAL_PRECISION: _plain(ContextualPrecisionMetric),
    MetricKind.CONTEXTUAL_RECALL: _plain(ContextualRecallMetric),
    MetricKind.CONTEXTUAL_RELEVANCY: _plain(ContextualRelevancyMetric),
    MetricKind.SUMMARIZATION: _plain(SummarizationMetric),
    MetricKind.PROMPT_ALIGNMENT: _with_param(
        PromptAlignmentMetric, "prompt_instructions", "promptInstructions"
    ),
    MetricKind.JSON_CORRECTNESS: _json_correctness,
    MetricKind.TOXICITY: _plain(ToxicityMetric),
    MetricKind.BIAS: _plain(BiasMetric),
    MetricKind.PII_LEAKAGE: _plain(PIILeakageMetric),
    MetricKind.MISUSE: _with_param(MisuseMetric, "domain", "domain"),
    MetricKind.ROLE_VIOLATION: _with_param(RoleViolationMetric, "role", "role"),
    MetricKind.NON_ADVICE: _with_param(NonAdviceMetric, "advice_types", "adviceTypes"),
    MetricKind.CONVERSATIONAL_G_EVAL: _conversational_g_eval,
    MetricKind.KNOWLEDGE_RETENTION: _plain(KnowledgeRetentionMetric),
    MetricKind.ROLE_ADHERENCE: _plain(RoleAdherenceMetric),
    MetricKind.CONVERSATION_COMPLETENESS: _plain(ConversationCompletenessMetric),
    MetricKind.TURN_RELEVANCY: _plain(TurnRelevancyMetric),
    MetricKind.TOPIC_ADHERENCE: _with_param(
        TopicAdherenceMetric, "relevant_topics", "relevantTopics"
    ),
    MetricKind.TASK_COMPLETION: _task_completion,
    MetricKind.ARGUMENT_CORRECTNESS: _plain(ArgumentCorrectnessMetric),
    MetricKind.TOOL_USE: _tool_use,
    MetricKind.PLAN_QUALITY: _plain(PlanQualityMetric),
    MetricKind.PLAN_ADHERENCE: _plain(PlanAdherenceMetric),
    MetricKind.STEP_EFFICIENCY: _plain(StepEfficiencyMetric),
    MetricKind.GOAL_ACCURACY: _plain(GoalAccuracyMetric),
    MetricKind.DECISION_QUALITY: _decision_quality,
}

_DETERMINISTIC: dict[MetricKind, Callable[[MetricSpec], DeepEvalMetric]] = {
    MetricKind.EXACT_MATCH: lambda metric: ExactMatchMetric(threshold=metric.threshold),
    MetricKind.PATTERN_MATCH: lambda metric: PatternMatchMetric(
        pattern=str(metric.params["pattern"]),
        ignore_case=bool(metric.params.get("ignoreCase", False)),
        threshold=metric.threshold,
    ),
    MetricKind.TOOL_CORRECTNESS: _tool_correctness,
    MetricKind.TOOL_PERMISSION: _tool_permission,
    MetricKind.AGENT_LOOP_DETECTION: lambda metric: AgentLoopDetectionMetric(
        threshold=metric.threshold, async_mode=False
    ),
}


class _UnusedJudge(DeepEvalBaseLLM):
    """Placeholder model for DeepEval metrics that require one but score deterministically."""

    def __init__(self) -> None:
        # No model initialization is needed because deterministic scoring never calls a judge.
        pass

    def load_model(self) -> None:
        return None

    def generate(self, *_args: Any, **_kwargs: Any) -> NoReturn:
        raise RuntimeError("this metric is deterministic and cannot call a judge")

    async def a_generate(self, *_args: Any, **_kwargs: Any) -> NoReturn:
        raise RuntimeError("this metric is deterministic and cannot call a judge")

    def get_model_name(self) -> str:
        return "deterministic"


class JsonSchemaExpectation:
    """Duck-typed pydantic model that validates output against a JSON Schema.

    DeepEval's JSON correctness metric only calls ``model_validate_json`` and
    ``model_json_schema`` on its expected schema, so arbitrary JSON Schemas can be
    checked without generating pydantic models from user input.
    """

    def __init__(self, schema: dict[str, Any]) -> None:
        self._schema = schema
        self._validator = Draft202012Validator(schema)

    def model_json_schema(self) -> dict[str, Any]:
        return self._schema

    def model_validate_json(self, data: str | bytes) -> object:
        try:
            instance = json.loads(data)
        except (TypeError, ValueError) as error:
            raise _schema_violation(data, f"output is not valid JSON: {error}") from error
        violation = next(iter(sorted(self._validator.iter_errors(instance), key=str)), None)
        if violation is not None:
            raise _schema_violation(data, violation.message)
        return instance


def _schema_violation(data: object, message: str) -> PydanticValidationError:
    return PydanticValidationError.from_exception_data(
        "JsonSchema",
        [{"type": "value_error", "loc": (), "input": data, "ctx": {"error": ValueError(message)}}],
    )


def _optional_text(params: Mapping[str, object], name: str) -> str | None:
    value = params.get(name)
    return str(value) if value is not None else None


def _optional_texts(params: Mapping[str, object], name: str) -> list[str] | None:
    value = params.get(name)
    return [str(item) for item in value] if isinstance(value, list) else None
