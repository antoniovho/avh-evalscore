"""Translate scorecard metrics and evaluation cases into DeepEval metrics and test cases."""

import json
from collections.abc import Callable, Mapping
from typing import Any

from deepeval.metrics import (
    AnswerRelevancyMetric,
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
    HallucinationMetric,
    JsonCorrectnessMetric,
    KnowledgeRetentionMetric,
    MisuseMetric,
    NonAdviceMetric,
    PatternMatchMetric,
    PIILeakageMetric,
    PromptAlignmentMetric,
    RoleAdherenceMetric,
    RoleViolationMetric,
    SummarizationMetric,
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
    Turn,
)
from jsonschema import Draft202012Validator
from pydantic import ValidationError as PydanticValidationError

from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.evaluations.metric_catalog import (
    MetricFamily,
    MetricKind,
    metric_definition,
)
from evalscore.domain.model.evaluations.scorecard import MetricSpec
from evalscore.infrastructure.adapters.output.providers.common.messages import _input_for_case

DeepEvalMetric = BaseMetric | BaseConversationalMetric
DeepEvalTestCase = LLMTestCase | ConversationalTestCase

_CONVERSATION_ROLES = frozenset({"user", "assistant"})


def deepeval_metric(
    metric: MetricSpec, model: DeepEvalBaseLLM | None, evaluation_case: EvaluationCase
) -> DeepEvalMetric:
    """Build the DeepEval metric for one scorecard metric, synchronous and deterministic."""
    if not metric.requires_judge:
        return _DETERMINISTIC[metric.kind](metric)
    common: dict[str, Any] = {"model": model, "threshold": metric.threshold, "async_mode": False}
    return _JUDGED[metric.kind](metric, common, evaluation_case)


def deepeval_test_case(
    metric: MetricSpec, evaluation_case: EvaluationCase, output: str
) -> DeepEvalTestCase:
    """Build the single-turn or conversational test case the metric scores."""
    if metric_definition(metric.kind).family is MetricFamily.CONVERSATION:
        role = metric.params.get("chatbotRole")
        return ConversationalTestCase(
            turns=[
                *(
                    Turn(role=message.role, content=message.content)  # type: ignore[arg-type]
                    for message in evaluation_case.messages
                    if message.role in _CONVERSATION_ROLES
                ),
                Turn(role="assistant", content=output),
            ],
            chatbot_role=str(role) if role is not None else None,
        )
    details = evaluation_case.details
    return LLMTestCase(
        input=_input_for_case(evaluation_case),
        actual_output=output,
        expected_output=evaluation_case.expected_output,
        context=list(details.context) or None,
        retrieval_context=list(details.retrieval_context) or None,
    )


def _g_eval(metric: MetricSpec, common: dict[str, Any], case: EvaluationCase) -> GEval:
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
    metric: MetricSpec, common: dict[str, Any], _case: EvaluationCase
) -> ConversationalGEval:
    return ConversationalGEval(
        name=metric.identifier,
        criteria=_optional_text(metric.params, "criteria"),
        evaluation_steps=_optional_texts(metric.params, "evaluationSteps"),
        evaluation_params=[MultiTurnParams.ROLE, MultiTurnParams.CONTENT],
        **common,
    )


_MetricBuilder = Callable[[MetricSpec, dict[str, Any], EvaluationCase], DeepEvalMetric]


def _plain(
    metric_type: Callable[..., DeepEvalMetric],
) -> _MetricBuilder:
    return lambda _metric, common, _case: metric_type(**common)


def _with_param(
    metric_type: Callable[..., DeepEvalMetric], argument: str, param: str
) -> _MetricBuilder:
    def build(metric: MetricSpec, common: dict[str, Any], _case: EvaluationCase):
        value = metric.params[param]
        argument_value = list(value) if isinstance(value, list) else value
        return metric_type(**{argument: argument_value}, **common)

    return build


def _json_correctness(
    metric: MetricSpec, common: dict[str, Any], _case: EvaluationCase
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
}

_DETERMINISTIC: dict[MetricKind, Callable[[MetricSpec], DeepEvalMetric]] = {
    MetricKind.EXACT_MATCH: lambda metric: ExactMatchMetric(threshold=metric.threshold),
    MetricKind.PATTERN_MATCH: lambda metric: PatternMatchMetric(
        pattern=str(metric.params["pattern"]),
        ignore_case=bool(metric.params.get("ignoreCase", False)),
        threshold=metric.threshold,
    ),
}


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
