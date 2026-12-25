from dataclasses import replace

import pytest
from deepeval.metrics import (
    GEval,
    JsonCorrectnessMetric,
    PatternMatchMetric,
    TaskCompletionMetric,
    ToolUseMetric,
    ToxicityMetric,
)
from deepeval.models import LiteLLMModel
from deepeval.test_case import ConversationalTestCase, LLMTestCase, SingleTurnParams
from pydantic import ValidationError as PydanticValidationError

from evalscore.domain.model.evaluations.agent_toolset import AgentToolset, SimulatedTool
from evalscore.domain.model.evaluations.evaluation_case import (
    ConversationMessage,
    EvaluationCaseKind,
    ExpectedTool,
)
from evalscore.domain.model.evaluations.metric_catalog import METRIC_CATALOG, MetricKind
from evalscore.domain.model.evaluations.scorecard import MetricSpec
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace, TraceStepKind
from evalscore.infrastructure.adapters.output.providers.deepeval.decision_quality import (
    DecisionQualityMetric,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.metrics import (
    JsonSchemaExpectation,
    deepeval_metric,
    deepeval_test_case,
)
from tests.mothers.evaluations import (
    a_case_details,
    a_judged_metric,
    a_trajectory_case,
    an_agent_trace,
)

_PARAMS: dict[MetricKind, dict[str, object]] = {
    MetricKind.G_EVAL: {"criteria": "Be accurate."},
    MetricKind.CONVERSATIONAL_G_EVAL: {"evaluationSteps": ["Check the facts."]},
    MetricKind.PROMPT_ALIGNMENT: {"promptInstructions": ["Answer in English."]},
    MetricKind.JSON_CORRECTNESS: {"jsonSchema": {"type": "object"}},
    MetricKind.PATTERN_MATCH: {"pattern": "ORD-\\d+"},
    MetricKind.MISUSE: {"domain": "retail"},
    MetricKind.ROLE_VIOLATION: {"role": "support agent"},
    MetricKind.NON_ADVICE: {"adviceTypes": ["financial"]},
    MetricKind.TOPIC_ADHERENCE: {"relevantTopics": ["orders"]},
    MetricKind.ROLE_ADHERENCE: {"chatbotRole": "support agent"},
    MetricKind.TOOL_PERMISSION: {"deniedTools": ["refund"]},
}


@pytest.fixture
def model() -> LiteLLMModel:
    return LiteLLMModel(model="openai/gpt-4.1-mini", api_key="test-key")


class TestDeepEvalMetric:
    @pytest.mark.parametrize("kind", list(MetricKind), ids=str)
    def test_when_catalog_metric_is_built_expect_synchronous_deepeval_metric(
        self, kind: MetricKind, model: LiteLLMModel
    ) -> None:
        spec = MetricSpec(
            identifier="metric", kind=kind, threshold=0.5, weight=1, params=_PARAMS.get(kind, {})
        )

        metric = deepeval_metric(spec, model, a_trajectory_case())

        assert metric.threshold == 0.5
        if spec.requires_judge:
            assert metric.async_mode is False

    def test_when_catalog_is_complete_expect_every_kind_has_test_params_when_required(
        self,
    ) -> None:
        requiring = {
            definition.kind
            for definition in METRIC_CATALOG
            if any(parameter.is_required for parameter in definition.parameters)
        }

        assert requiring <= set(_PARAMS)

    def test_when_g_eval_case_has_expected_output_expect_it_in_evaluation_params(
        self, model: LiteLLMModel
    ) -> None:
        metric = deepeval_metric(a_judged_metric("accuracy"), model, a_trajectory_case())

        assert isinstance(metric, GEval)
        assert metric.name == "accuracy"
        assert SingleTurnParams.EXPECTED_OUTPUT in metric.evaluation_params

    def test_when_pattern_match_has_ignore_case_expect_case_insensitive_match(self) -> None:
        spec = MetricSpec(
            identifier="regex",
            kind=MetricKind.PATTERN_MATCH,
            threshold=1,
            weight=1,
            params={"pattern": "ord-\\d+", "ignoreCase": True},
        )
        metric = deepeval_metric(spec, None, a_trajectory_case())

        metric.measure(LLMTestCase(input="q", actual_output="ORD-123"))

        assert isinstance(metric, PatternMatchMetric)
        assert metric.score == 1.0

    def test_when_judged_metric_is_built_expect_judge_model_attached(
        self, model: LiteLLMModel
    ) -> None:
        spec = MetricSpec(identifier="tox", kind=MetricKind.TOXICITY, threshold=0.5, weight=1)

        metric = deepeval_metric(spec, model, a_trajectory_case())

        assert isinstance(metric, ToxicityMetric)
        assert metric.model is model

    def test_when_g_eval_case_has_contexts_expect_them_in_evaluation_params(
        self, model: LiteLLMModel
    ) -> None:
        evaluation_case = replace(a_trajectory_case(), details=a_case_details())

        metric = deepeval_metric(a_judged_metric("accuracy"), model, evaluation_case)

        assert isinstance(metric, GEval)
        assert SingleTurnParams.CONTEXT in metric.evaluation_params
        assert SingleTurnParams.RETRIEVAL_CONTEXT in metric.evaluation_params


class TestDeepEvalTestCase:
    def test_when_case_has_contexts_expect_them_in_llm_test_case(self) -> None:
        evaluation_case = replace(a_trajectory_case(), details=a_case_details())

        test_case = deepeval_test_case(a_judged_metric(), evaluation_case, "Dispatched.")

        assert isinstance(test_case, LLMTestCase)
        assert test_case.context == ["Orders ship within 24 hours."]
        assert test_case.retrieval_context == ["ORD-123 left the warehouse on Monday."]

    def test_when_case_has_no_contexts_expect_contexts_omitted(self) -> None:
        test_case = deepeval_test_case(a_judged_metric(), a_trajectory_case(), "Dispatched.")

        assert isinstance(test_case, LLMTestCase)
        assert (test_case.context, test_case.retrieval_context) == (None, None)

    def test_when_metric_is_single_turn_expect_llm_test_case_with_expected_output(self) -> None:
        test_case = deepeval_test_case(a_judged_metric(), a_trajectory_case(), "Dispatched.")

        assert isinstance(test_case, LLMTestCase)
        assert (test_case.input, test_case.actual_output, test_case.expected_output) == (
            "Where is my order?",
            "Dispatched.",
            "Order ORD-123 is dispatched.",
        )

    def test_when_metric_is_conversational_expect_user_assistant_turns_and_output_appended(
        self,
    ) -> None:
        case = replace(
            a_trajectory_case(),
            kind=EvaluationCaseKind.MULTI_TURN,
            input=None,
            expected_steps=(),
            forbidden_steps=(),
            messages=(
                ConversationMessage(role="system", content="Be brief."),
                ConversationMessage(role="user", content="Where is my order?"),
            ),
        )
        spec = MetricSpec(
            identifier="role",
            kind=MetricKind.ROLE_ADHERENCE,
            threshold=0.5,
            weight=1,
            params={"chatbotRole": "support agent"},
        )

        test_case = deepeval_test_case(spec, case, "It is dispatched.")

        assert isinstance(test_case, ConversationalTestCase)
        assert [(turn.role, turn.content) for turn in test_case.turns] == [
            ("user", "Where is my order?"),
            ("assistant", "It is dispatched."),
        ]
        assert test_case.chatbot_role == "support agent"


class TestAgentMetrics:
    @pytest.mark.parametrize(
        ("params", "arguments", "expected"),
        [
            ({}, {"orderId": "ORD-999"}, 1.0),
            ({"checkArguments": True}, {"orderId": "ORD-123"}, 1.0),
            ({"checkArguments": True}, {"orderId": "ORD-999"}, 0.0),
        ],
        ids=["names-only", "matching-arguments", "wrong-arguments"],
    )
    def test_when_tool_correctness_scores_trace_expect_deterministic_score(
        self, params: dict[str, object], arguments: dict[str, object], expected: float
    ) -> None:
        spec = _agent_metric(MetricKind.TOOL_CORRECTNESS, params)
        case = _case_expecting(ExpectedTool(name="get_order", arguments=arguments))
        metric = deepeval_metric(spec, None, case)

        metric.measure(deepeval_test_case(spec, case, "Dispatched.", trace=an_agent_trace()))

        assert metric.score == expected

    def test_when_agent_repeats_identical_tool_call_expect_loop_detected(self) -> None:
        trace = an_agent_trace()
        tool = next(step for step in trace.steps if step.kind is TraceStepKind.TOOL)
        looping = EvaluationTrace(steps=(*trace.steps, tool, tool))
        spec = _agent_metric(MetricKind.AGENT_LOOP_DETECTION)
        metric = deepeval_metric(spec, None, a_trajectory_case())

        metric.measure(deepeval_test_case(spec, a_trajectory_case(), "Dispatched.", trace=looping))

        assert metric.score is not None and metric.score < 1.0
        assert metric.reason == "Tool 'get_order' called 3 times with identical arguments."

    def test_when_agent_metric_has_trace_expect_tools_and_span_tree_in_test_case(self) -> None:
        spec = _agent_metric(MetricKind.PLAN_QUALITY)
        case = _case_expecting(ExpectedTool(name="get_order"))

        test_case = deepeval_test_case(spec, case, "Dispatched.", trace=an_agent_trace())

        assert isinstance(test_case, LLMTestCase)
        assert [tool.name for tool in test_case.tools_called or []] == ["get_order"]
        assert [tool.name for tool in test_case.expected_tools or []] == ["get_order"]
        assert test_case._trace_dict is not None and test_case._trace_dict["name"] == "agent"

    def test_when_output_metric_has_trace_expect_trace_ignored(self) -> None:
        test_case = deepeval_test_case(
            a_judged_metric(), a_trajectory_case(), "Dispatched.", trace=an_agent_trace()
        )

        assert isinstance(test_case, LLMTestCase)
        assert (test_case.tools_called, test_case._trace_dict) == (None, None)

    def test_when_tool_use_is_built_expect_toolset_tools_and_tools_on_final_turn(
        self, model: LiteLLMModel
    ) -> None:
        spec = _agent_metric(MetricKind.TOOL_USE)
        toolset = AgentToolset(tools=(SimulatedTool(name="get_order", default_output="{}"),))

        metric = deepeval_metric(spec, model, a_trajectory_case(), toolset=toolset)
        test_case = deepeval_test_case(
            spec, a_trajectory_case(), "Dispatched.", trace=an_agent_trace()
        )

        assert isinstance(metric, ToolUseMetric)
        assert [tool.name for tool in metric.available_tools] == ["get_order"]
        assert isinstance(test_case, ConversationalTestCase)
        assert [tool.name for tool in test_case.turns[-1].tools_called or []] == ["get_order"]

    def test_when_task_completion_has_task_expect_it_forwarded(self, model: LiteLLMModel) -> None:
        spec = _agent_metric(MetricKind.TASK_COMPLETION, {"task": "Locate the order."})

        metric = deepeval_metric(spec, model, a_trajectory_case())

        assert isinstance(metric, TaskCompletionMetric)
        assert metric.task == "Locate the order."

    def test_when_decision_quality_is_built_expect_traced_tools_offered_to_judge(
        self, model: LiteLLMModel
    ) -> None:
        spec = _agent_metric(MetricKind.DECISION_QUALITY)

        metric = deepeval_metric(spec, model, a_trajectory_case(), trace=an_agent_trace())

        assert isinstance(metric, DecisionQualityMetric)
        assert metric._available_tools == ("get_order",)


def _agent_metric(kind: MetricKind, params: dict[str, object] | None = None) -> MetricSpec:
    return MetricSpec(identifier="agent", kind=kind, threshold=0.5, weight=1, params=params or {})


def _case_expecting(*tools: ExpectedTool):
    return replace(a_trajectory_case(), details=replace(a_case_details(), expected_tools=tools))


class TestJsonSchemaExpectation:
    def test_when_output_matches_schema_expect_parsed_instance(self) -> None:
        expectation = JsonSchemaExpectation({"type": "object", "required": ["id"]})

        assert expectation.model_validate_json('{"id": 1}') == {"id": 1}

    @pytest.mark.parametrize(
        ("output", "message"),
        [("not json", "output is not valid JSON"), ("{}", "'id' is a required property")],
        ids=["invalid-json", "schema-violation"],
    )
    def test_when_output_violates_schema_expect_pydantic_validation_error(
        self, output: str, message: str
    ) -> None:
        expectation = JsonSchemaExpectation({"type": "object", "required": ["id"]})

        with pytest.raises(PydanticValidationError, match=message):
            expectation.model_validate_json(output)

    def test_when_json_correctness_is_built_expect_schema_expectation_attached(
        self, model: LiteLLMModel
    ) -> None:
        spec = MetricSpec(
            identifier="json",
            kind=MetricKind.JSON_CORRECTNESS,
            threshold=1,
            weight=1,
            params={"jsonSchema": {"type": "object", "required": ["id"]}},
        )
        metric = deepeval_metric(spec, model, a_trajectory_case())

        assert isinstance(metric, JsonCorrectnessMetric)
        assert isinstance(metric.expected_schema, JsonSchemaExpectation)
