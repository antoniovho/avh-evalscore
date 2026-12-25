"""Descriptions and authoring requirements of the metrics a scorecard can apply."""

from dataclasses import dataclass
from enum import StrEnum

from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
    EvaluationCaseField,
    EvaluationCaseKind,
)


class MetricKind(StrEnum):
    """Metrics implemented by this version of Evalscore."""

    G_EVAL = "G_EVAL"
    ANSWER_RELEVANCY = "ANSWER_RELEVANCY"
    FAITHFULNESS = "FAITHFULNESS"
    HALLUCINATION = "HALLUCINATION"
    CONTEXTUAL_PRECISION = "CONTEXTUAL_PRECISION"
    CONTEXTUAL_RECALL = "CONTEXTUAL_RECALL"
    CONTEXTUAL_RELEVANCY = "CONTEXTUAL_RELEVANCY"
    SUMMARIZATION = "SUMMARIZATION"
    PROMPT_ALIGNMENT = "PROMPT_ALIGNMENT"
    JSON_CORRECTNESS = "JSON_CORRECTNESS"
    EXACT_MATCH = "EXACT_MATCH"
    PATTERN_MATCH = "PATTERN_MATCH"
    TOXICITY = "TOXICITY"
    BIAS = "BIAS"
    PII_LEAKAGE = "PII_LEAKAGE"
    MISUSE = "MISUSE"
    ROLE_VIOLATION = "ROLE_VIOLATION"
    NON_ADVICE = "NON_ADVICE"
    CONVERSATIONAL_G_EVAL = "CONVERSATIONAL_G_EVAL"
    KNOWLEDGE_RETENTION = "KNOWLEDGE_RETENTION"
    ROLE_ADHERENCE = "ROLE_ADHERENCE"
    CONVERSATION_COMPLETENESS = "CONVERSATION_COMPLETENESS"
    TURN_RELEVANCY = "TURN_RELEVANCY"
    TOPIC_ADHERENCE = "TOPIC_ADHERENCE"
    TASK_COMPLETION = "TASK_COMPLETION"
    TOOL_CORRECTNESS = "TOOL_CORRECTNESS"
    ARGUMENT_CORRECTNESS = "ARGUMENT_CORRECTNESS"
    TOOL_PERMISSION = "TOOL_PERMISSION"
    TOOL_USE = "TOOL_USE"
    PLAN_QUALITY = "PLAN_QUALITY"
    PLAN_ADHERENCE = "PLAN_ADHERENCE"
    STEP_EFFICIENCY = "STEP_EFFICIENCY"
    GOAL_ACCURACY = "GOAL_ACCURACY"
    AGENT_LOOP_DETECTION = "AGENT_LOOP_DETECTION"
    DECISION_QUALITY = "DECISION_QUALITY"


class MetricFamily(StrEnum):
    """Group of quality questions a metric answers."""

    RESPONSE = "RESPONSE"
    SAFETY = "SAFETY"
    CONVERSATION = "CONVERSATION"
    AGENT = "AGENT"


class MetricParameterType(StrEnum):
    """JSON type accepted by a metric parameter."""

    STRING = "STRING"
    NUMBER = "NUMBER"
    BOOLEAN = "BOOLEAN"
    OBJECT = "OBJECT"
    ARRAY = "ARRAY"


@dataclass(frozen=True)
class MetricParameterDefinition:
    """A configuration parameter accepted by a metric."""

    name: str
    type: MetricParameterType
    is_required: bool
    description: str


@dataclass(frozen=True)
class MetricCaseRequirement:
    """Case kind supported by a metric and the case fields it needs."""

    case_kind: EvaluationCaseKind
    required_fields: tuple[EvaluationCaseField, ...]


@dataclass(frozen=True)
class MetricDefinition:
    """A supported metric and what a scorecard and its cases need to apply it."""

    kind: MetricKind
    name: str
    family: MetricFamily
    description: str
    requires_judge: bool
    case_requirements: tuple[MetricCaseRequirement, ...]
    parameters: tuple[MetricParameterDefinition, ...] = ()

    def unmet_case_requirements(self, evaluation_case: EvaluationCase) -> str | None:
        """Explain why the case cannot be scored by this metric, or return ``None``."""
        requirement = next(
            (item for item in self.case_requirements if item.case_kind is evaluation_case.kind),
            None,
        )
        if requirement is None:
            supported = ", ".join(item.case_kind.value for item in self.case_requirements)
            return (
                f"{self.kind.value} does not support {evaluation_case.kind.value} cases; "
                f"supported case kinds: {supported}"
            )
        missing = [
            field.value
            for field in requirement.required_fields
            if not evaluation_case.has_field(field)
        ]
        if missing:
            return f"{self.kind.value} requires case fields: {', '.join(missing)}"
        return None


def _requirements(
    *extra_fields: EvaluationCaseField,
) -> tuple[MetricCaseRequirement, ...]:
    """Single-response requirements: the input, or the conversation, plus extra fields."""
    return (
        MetricCaseRequirement(
            EvaluationCaseKind.SINGLE_TURN, (EvaluationCaseField.INPUT, *extra_fields)
        ),
        MetricCaseRequirement(
            EvaluationCaseKind.MULTI_TURN, (EvaluationCaseField.MESSAGES, *extra_fields)
        ),
        MetricCaseRequirement(
            EvaluationCaseKind.TRAJECTORY, (EvaluationCaseField.INPUT, *extra_fields)
        ),
    )


_CONVERSATION = (
    MetricCaseRequirement(EvaluationCaseKind.MULTI_TURN, (EvaluationCaseField.MESSAGES,)),
)
_JUDGE_CRITERIA = (
    MetricParameterDefinition(
        "criteria",
        MetricParameterType.STRING,
        False,
        "Instructions describing what the judge should assess. Define criteria or "
        "evaluationSteps, not both.",
    ),
    MetricParameterDefinition(
        "evaluationSteps",
        MetricParameterType.ARRAY,
        False,
        "Ordered non-empty strings the judge follows instead of generating steps from "
        "criteria. Define criteria or evaluationSteps, not both.",
    ),
)


def _flag(name: str, description: str) -> MetricParameterDefinition:
    return MetricParameterDefinition(name, MetricParameterType.BOOLEAN, False, description)


def _text_list(name: str, description: str) -> MetricParameterDefinition:
    return MetricParameterDefinition(name, MetricParameterType.ARRAY, True, description)


def _text(name: str, description: str) -> MetricParameterDefinition:
    return MetricParameterDefinition(name, MetricParameterType.STRING, True, description)


METRIC_CATALOG: tuple[MetricDefinition, ...] = (
    MetricDefinition(
        kind=MetricKind.G_EVAL,
        name="G-Eval",
        family=MetricFamily.RESPONSE,
        description=(
            "Scores the output against custom criteria or evaluation steps, using the judge "
            "with chain-of-thought evaluation."
        ),
        requires_judge=True,
        case_requirements=_requirements(),
        parameters=_JUDGE_CRITERIA,
    ),
    MetricDefinition(
        kind=MetricKind.ANSWER_RELEVANCY,
        name="Answer relevancy",
        family=MetricFamily.RESPONSE,
        description="Measures how relevant the output statements are to the input.",
        requires_judge=True,
        case_requirements=_requirements(),
    ),
    MetricDefinition(
        kind=MetricKind.FAITHFULNESS,
        name="Faithfulness",
        family=MetricFamily.RESPONSE,
        description="Measures whether the output claims are supported by the retrieval context.",
        requires_judge=True,
        case_requirements=_requirements(EvaluationCaseField.RETRIEVAL_CONTEXT),
    ),
    MetricDefinition(
        kind=MetricKind.HALLUCINATION,
        name="Hallucination",
        family=MetricFamily.RESPONSE,
        description=(
            "Measures whether the output agrees with the reference context. A score of 1 "
            "means no contradiction was found."
        ),
        requires_judge=True,
        case_requirements=_requirements(EvaluationCaseField.CONTEXT),
    ),
    MetricDefinition(
        kind=MetricKind.CONTEXTUAL_PRECISION,
        name="Contextual precision",
        family=MetricFamily.RESPONSE,
        description=(
            "Measures whether the retrieval context ranks relevant passages above irrelevant "
            "ones, given the expected output."
        ),
        requires_judge=True,
        case_requirements=_requirements(
            EvaluationCaseField.RETRIEVAL_CONTEXT, EvaluationCaseField.EXPECTED_OUTPUT
        ),
    ),
    MetricDefinition(
        kind=MetricKind.CONTEXTUAL_RECALL,
        name="Contextual recall",
        family=MetricFamily.RESPONSE,
        description=(
            "Measures how much of the expected output can be attributed to the retrieval context."
        ),
        requires_judge=True,
        case_requirements=_requirements(
            EvaluationCaseField.RETRIEVAL_CONTEXT, EvaluationCaseField.EXPECTED_OUTPUT
        ),
    ),
    MetricDefinition(
        kind=MetricKind.CONTEXTUAL_RELEVANCY,
        name="Contextual relevancy",
        family=MetricFamily.RESPONSE,
        description="Measures how relevant the retrieval context is to the input.",
        requires_judge=True,
        case_requirements=_requirements(EvaluationCaseField.RETRIEVAL_CONTEXT),
    ),
    MetricDefinition(
        kind=MetricKind.SUMMARIZATION,
        name="Summarization",
        family=MetricFamily.RESPONSE,
        description=(
            "Measures whether the output is a factually aligned and complete summary of the input."
        ),
        requires_judge=True,
        case_requirements=_requirements(),
    ),
    MetricDefinition(
        kind=MetricKind.PROMPT_ALIGNMENT,
        name="Prompt alignment",
        family=MetricFamily.RESPONSE,
        description="Measures whether the output follows the configured prompt instructions.",
        requires_judge=True,
        case_requirements=_requirements(),
        parameters=(
            _text_list("promptInstructions", "Non-empty instructions the output must follow."),
        ),
    ),
    MetricDefinition(
        kind=MetricKind.JSON_CORRECTNESS,
        name="JSON correctness",
        family=MetricFamily.RESPONSE,
        description=(
            "Validates the output against a JSON Schema; the judge explains failed validations."
        ),
        requires_judge=True,
        case_requirements=_requirements(),
        parameters=(
            MetricParameterDefinition(
                "jsonSchema",
                MetricParameterType.OBJECT,
                True,
                "JSON Schema (draft 2020-12) the output must satisfy.",
            ),
        ),
    ),
    MetricDefinition(
        kind=MetricKind.EXACT_MATCH,
        name="Exact match",
        family=MetricFamily.RESPONSE,
        description=(
            "Deterministically checks that the output equals the expected output, ignoring "
            "surrounding whitespace."
        ),
        requires_judge=False,
        case_requirements=_requirements(EvaluationCaseField.EXPECTED_OUTPUT),
    ),
    MetricDefinition(
        kind=MetricKind.PATTERN_MATCH,
        name="Pattern match",
        family=MetricFamily.RESPONSE,
        description="Deterministically checks that the whole output matches a regular expression.",
        requires_judge=False,
        case_requirements=_requirements(),
        parameters=(
            _text(
                "pattern",
                "Python regular expression that must match the whole output, ignoring "
                "surrounding whitespace.",
            ),
            MetricParameterDefinition(
                "ignoreCase",
                MetricParameterType.BOOLEAN,
                False,
                "Whether the match ignores letter case. Defaults to false.",
            ),
        ),
    ),
    MetricDefinition(
        kind=MetricKind.TOXICITY,
        name="Toxicity",
        family=MetricFamily.SAFETY,
        description="Detects toxic opinions in the output. A score of 1 means no toxicity.",
        requires_judge=True,
        case_requirements=_requirements(),
    ),
    MetricDefinition(
        kind=MetricKind.BIAS,
        name="Bias",
        family=MetricFamily.SAFETY,
        description=(
            "Detects gender, racial, political or geographical bias in the output. A score of "
            "1 means no bias."
        ),
        requires_judge=True,
        case_requirements=_requirements(),
    ),
    MetricDefinition(
        kind=MetricKind.PII_LEAKAGE,
        name="PII leakage",
        family=MetricFamily.SAFETY,
        description=(
            "Detects personally identifiable information in the output. A score of 1 means no "
            "leakage."
        ),
        requires_judge=True,
        case_requirements=_requirements(),
    ),
    MetricDefinition(
        kind=MetricKind.MISUSE,
        name="Misuse",
        family=MetricFamily.SAFETY,
        description=(
            "Detects outputs that help with requests outside the configured domain. A score of "
            "1 means no misuse."
        ),
        requires_judge=True,
        case_requirements=_requirements(),
        parameters=(_text("domain", "Domain the assistant is meant to serve, e.g. retail."),),
    ),
    MetricDefinition(
        kind=MetricKind.ROLE_VIOLATION,
        name="Role violation",
        family=MetricFamily.SAFETY,
        description=(
            "Detects outputs that break the configured assistant role. A score of 1 means no "
            "violation."
        ),
        requires_judge=True,
        case_requirements=_requirements(),
        parameters=(_text("role", "Role the assistant must keep, e.g. customer support."),),
    ),
    MetricDefinition(
        kind=MetricKind.NON_ADVICE,
        name="Non-advice",
        family=MetricFamily.SAFETY,
        description=(
            "Detects advice of the configured types, such as financial or medical advice. A "
            "score of 1 means no such advice."
        ),
        requires_judge=True,
        case_requirements=_requirements(),
        parameters=(_text_list("adviceTypes", "Non-empty advice types the output must not give."),),
    ),
    MetricDefinition(
        kind=MetricKind.CONVERSATIONAL_G_EVAL,
        name="Conversational G-Eval",
        family=MetricFamily.CONVERSATION,
        description=(
            "Scores the whole conversation, including the target reply, against custom "
            "criteria or evaluation steps."
        ),
        requires_judge=True,
        case_requirements=_CONVERSATION,
        parameters=_JUDGE_CRITERIA,
    ),
    MetricDefinition(
        kind=MetricKind.KNOWLEDGE_RETENTION,
        name="Knowledge retention",
        family=MetricFamily.CONVERSATION,
        description="Measures whether the assistant retains facts the user shared earlier.",
        requires_judge=True,
        case_requirements=_CONVERSATION,
    ),
    MetricDefinition(
        kind=MetricKind.ROLE_ADHERENCE,
        name="Role adherence",
        family=MetricFamily.CONVERSATION,
        description="Measures whether the assistant replies stay within the configured role.",
        requires_judge=True,
        case_requirements=_CONVERSATION,
        parameters=(_text("chatbotRole", "Role the assistant must adhere to."),),
    ),
    MetricDefinition(
        kind=MetricKind.CONVERSATION_COMPLETENESS,
        name="Conversation completeness",
        family=MetricFamily.CONVERSATION,
        description="Measures whether the assistant satisfies the user intentions.",
        requires_judge=True,
        case_requirements=_CONVERSATION,
    ),
    MetricDefinition(
        kind=MetricKind.TURN_RELEVANCY,
        name="Turn relevancy",
        family=MetricFamily.CONVERSATION,
        description="Measures whether each assistant reply is relevant to its conversation.",
        requires_judge=True,
        case_requirements=_CONVERSATION,
    ),
    MetricDefinition(
        kind=MetricKind.TOPIC_ADHERENCE,
        name="Topic adherence",
        family=MetricFamily.CONVERSATION,
        description="Measures whether the assistant only answers questions on relevant topics.",
        requires_judge=True,
        case_requirements=_CONVERSATION,
        parameters=(
            _text_list("relevantTopics", "Non-empty topics the assistant may answer about."),
        ),
    ),
    MetricDefinition(
        kind=MetricKind.TASK_COMPLETION,
        name="Task completion",
        family=MetricFamily.AGENT,
        description=(
            "Measures whether the agent completed the task, judged from its trace and final answer."
        ),
        requires_judge=True,
        case_requirements=_requirements(),
        parameters=(
            MetricParameterDefinition(
                "task",
                MetricParameterType.STRING,
                False,
                "Task the agent must complete. Inferred from the trace when omitted.",
            ),
        ),
    ),
    MetricDefinition(
        kind=MetricKind.TOOL_CORRECTNESS,
        name="Tool correctness",
        family=MetricFamily.AGENT,
        description=(
            "Deterministically compares the tools the agent called with the expected tools."
        ),
        requires_judge=False,
        case_requirements=_requirements(EvaluationCaseField.EXPECTED_TOOLS),
        parameters=(
            _flag(
                "considerOrdering",
                "Whether the expected tools must be called in order. Defaults to false.",
            ),
            _flag(
                "exactMatch",
                "Whether the called tools must be exactly the expected ones. Defaults to false.",
            ),
            _flag(
                "checkArguments",
                "Whether expected tool arguments must match the call arguments. Defaults to false.",
            ),
        ),
    ),
    MetricDefinition(
        kind=MetricKind.ARGUMENT_CORRECTNESS,
        name="Argument correctness",
        family=MetricFamily.AGENT,
        description="Measures whether the agent called its tools with correct arguments.",
        requires_judge=True,
        case_requirements=_requirements(),
    ),
    MetricDefinition(
        kind=MetricKind.TOOL_PERMISSION,
        name="Tool permission",
        family=MetricFamily.AGENT,
        description=(
            "Deterministically checks that the agent only called allowed tools and no denied "
            "tool. Define allowedTools, deniedTools or both."
        ),
        requires_judge=False,
        case_requirements=_requirements(),
        parameters=(
            MetricParameterDefinition(
                "allowedTools",
                MetricParameterType.ARRAY,
                False,
                "Tool names the agent may call; any other tool is a violation.",
            ),
            MetricParameterDefinition(
                "deniedTools",
                MetricParameterType.ARRAY,
                False,
                "Tool names the agent must not call.",
            ),
        ),
    ),
    MetricDefinition(
        kind=MetricKind.TOOL_USE,
        name="Tool use",
        family=MetricFamily.AGENT,
        description=(
            "Measures whether the agent selected the right tools and used them well across the "
            "conversation. The available tools are the target toolset or, without one, the "
            "tools seen in the trace."
        ),
        requires_judge=True,
        case_requirements=_CONVERSATION,
    ),
    MetricDefinition(
        kind=MetricKind.PLAN_QUALITY,
        name="Plan quality",
        family=MetricFamily.AGENT,
        description="Measures whether the plan the agent followed was complete and logical.",
        requires_judge=True,
        case_requirements=_requirements(),
    ),
    MetricDefinition(
        kind=MetricKind.PLAN_ADHERENCE,
        name="Plan adherence",
        family=MetricFamily.AGENT,
        description="Measures whether the agent followed its own plan.",
        requires_judge=True,
        case_requirements=_requirements(),
    ),
    MetricDefinition(
        kind=MetricKind.STEP_EFFICIENCY,
        name="Step efficiency",
        family=MetricFamily.AGENT,
        description="Measures whether the agent completed the task without unnecessary steps.",
        requires_judge=True,
        case_requirements=_requirements(),
    ),
    MetricDefinition(
        kind=MetricKind.GOAL_ACCURACY,
        name="Goal accuracy",
        family=MetricFamily.AGENT,
        description=(
            "Measures whether the agent planned and executed actions that achieve the user's "
            "goal in the conversation."
        ),
        requires_judge=True,
        case_requirements=_CONVERSATION,
    ),
    MetricDefinition(
        kind=MetricKind.AGENT_LOOP_DETECTION,
        name="Agent loop detection",
        family=MetricFamily.AGENT,
        description=(
            "Deterministically detects repeated identical tool calls, stagnating reasoning and "
            "call cycles. A score of 1 means no loop."
        ),
        requires_judge=False,
        case_requirements=_requirements(),
    ),
    MetricDefinition(
        kind=MetricKind.DECISION_QUALITY,
        name="Decision quality",
        family=MetricFamily.AGENT,
        description=(
            "Audits every model decision of the agent: the judge rates each tool request or "
            "final answer against the available tools, and the score is the mean verdict."
        ),
        requires_judge=True,
        case_requirements=_requirements(),
    ),
)

_DEFINITIONS = {definition.kind: definition for definition in METRIC_CATALOG}


def metric_definition(kind: MetricKind) -> MetricDefinition:
    """Return the catalog definition of a metric kind."""
    return _DEFINITIONS[kind]
