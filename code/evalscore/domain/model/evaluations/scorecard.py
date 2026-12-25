"""Scorecards: the optional judge and the metrics applied to every evaluation case."""

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from evalscore.domain.model.evaluations.metric_catalog import (
    MetricKind,
    MetricParameterType,
    metric_definition,
)
from evalscore.domain.model.exceptions.judge_required_error import JudgeRequiredError
from evalscore.domain.model.exceptions.validation_error import ValidationError

MAX_SCORECARD_METRICS = 100
MAX_METRIC_ID_LENGTH = 100
_METRIC_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
_JUDGE_CRITERIA_KINDS = {MetricKind.G_EVAL, MetricKind.CONVERSATIONAL_G_EVAL}


@dataclass(frozen=True)
class JudgeConfiguration:
    """Configured profile and model used to create the LLM judge."""

    profile: str
    model: str

    def __post_init__(self) -> None:
        if not self.profile.strip() or not self.model.strip():
            raise ValidationError("judge profile and model cannot be empty")


@dataclass(frozen=True)
class MetricSpec:
    """One metric of a scorecard, identified uniquely within that scorecard."""

    identifier: str
    kind: MetricKind
    threshold: float
    weight: float
    params: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if len(self.identifier) > MAX_METRIC_ID_LENGTH or not _METRIC_ID_PATTERN.fullmatch(
            self.identifier
        ):
            raise ValidationError(
                f"metric id '{self.identifier}' must start with a letter or digit, contain only "
                f"letters, digits, '_', '.' or '-', and have at most {MAX_METRIC_ID_LENGTH} "
                "characters"
            )
        if not math.isfinite(self.threshold) or not 0 <= self.threshold <= 1:
            raise ValidationError(f"metric '{self.identifier}' threshold must be between 0 and 1")
        if not math.isfinite(self.weight) or self.weight <= 0:
            raise ValidationError(f"metric '{self.identifier}' weight must be positive")
        _validate_params(self)

    @property
    def requires_judge(self) -> bool:
        """Return whether this metric needs an LLM judge."""
        return metric_definition(self.kind).requires_judge


@dataclass(frozen=True)
class Scorecard:
    """Optional judge and the ordered metrics applied to each evaluation case."""

    judge: JudgeConfiguration | None
    metrics: tuple[MetricSpec, ...]

    def __post_init__(self) -> None:
        if not 1 <= len(self.metrics) <= MAX_SCORECARD_METRICS:
            raise ValidationError(
                f"a scorecard requires between 1 and {MAX_SCORECARD_METRICS} metrics"
            )
        identifiers = [metric.identifier for metric in self.metrics]
        duplicates = sorted({item for item in identifiers if identifiers.count(item) > 1})
        if duplicates:
            raise ValidationError(f"scorecard metric ids must be unique: {', '.join(duplicates)}")
        if self.judge is None:
            needing_judge = tuple(
                metric.identifier for metric in self.metrics if metric.requires_judge
            )
            if needing_judge:
                raise JudgeRequiredError(needing_judge)


def _validate_params(metric: MetricSpec) -> None:
    definition = metric_definition(metric.kind)
    accepted = {parameter.name: parameter for parameter in definition.parameters}
    unknown = sorted(set(metric.params) - set(accepted))
    if unknown:
        raise ValidationError(
            f"metric '{metric.identifier}' ({metric.kind.value}) does not accept parameters: "
            + ", ".join(unknown)
        )
    for name, parameter in accepted.items():
        if name not in metric.params:
            if parameter.is_required:
                raise ValidationError(
                    f"metric '{metric.identifier}' ({metric.kind.value}) requires parameter "
                    f"'{name}'"
                )
            continue
        if not _has_type(metric.params[name], parameter.type):
            raise ValidationError(
                f"metric '{metric.identifier}' parameter '{name}' must be a "
                f"{_type_description(parameter.type)}"
            )
    _validate_kind_specific_params(metric)


def _has_type(value: object, parameter_type: MetricParameterType) -> bool:
    match parameter_type:
        case MetricParameterType.STRING:
            return isinstance(value, str) and bool(value.strip())
        case MetricParameterType.NUMBER:
            return isinstance(value, int | float) and not isinstance(value, bool)
        case MetricParameterType.BOOLEAN:
            return isinstance(value, bool)
        case MetricParameterType.OBJECT:
            return isinstance(value, Mapping)
        case MetricParameterType.ARRAY:
            return (
                isinstance(value, list)
                and bool(value)
                and all(isinstance(item, str) and item.strip() for item in value)
            )


def _type_description(parameter_type: MetricParameterType) -> str:
    return {
        MetricParameterType.STRING: "non-empty string",
        MetricParameterType.NUMBER: "number",
        MetricParameterType.BOOLEAN: "boolean",
        MetricParameterType.OBJECT: "JSON object",
        MetricParameterType.ARRAY: "non-empty array of non-empty strings",
    }[parameter_type]


def _validate_kind_specific_params(metric: MetricSpec) -> None:
    if metric.kind in _JUDGE_CRITERIA_KINDS:
        defined = [name for name in ("criteria", "evaluationSteps") if name in metric.params]
        if len(defined) != 1:
            raise ValidationError(
                f"metric '{metric.identifier}' ({metric.kind.value}) requires exactly one of "
                "'criteria' or 'evaluationSteps'"
            )
    if metric.kind is MetricKind.PATTERN_MATCH:
        try:
            re.compile(str(metric.params["pattern"]))
        except re.error as error:
            raise ValidationError(
                f"metric '{metric.identifier}' pattern is not a valid regular expression: {error}"
            ) from error
    if metric.kind is MetricKind.TOOL_PERMISSION and not (
        {"allowedTools", "deniedTools"} & set(metric.params)
    ):
        raise ValidationError(
            f"metric '{metric.identifier}' (TOOL_PERMISSION) requires 'allowedTools', "
            "'deniedTools' or both"
        )
    if metric.kind is MetricKind.JSON_CORRECTNESS:
        try:
            Draft202012Validator.check_schema(metric.params["jsonSchema"])
        except SchemaError as error:
            raise ValidationError(
                f"metric '{metric.identifier}' jsonSchema is not a valid JSON Schema: "
                f"{error.message}"
            ) from error
