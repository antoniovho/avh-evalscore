import pytest

from evalscore.domain.model.evaluations.metric_catalog import MetricKind
from evalscore.domain.model.evaluations.scorecard import (
    MAX_SCORECARD_METRICS,
    JudgeConfiguration,
    MetricSpec,
    Scorecard,
)
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin
from evalscore.domain.model.exceptions.judge_required_error import JudgeRequiredError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from tests.mothers.evaluations import a_deterministic_metric, a_judge, a_judged_metric


class TestMetricSpec:
    def test_when_threshold_is_above_one_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="threshold must be between 0 and 1"):
            MetricSpec(identifier="exact", kind=MetricKind.EXACT_MATCH, threshold=1.01, weight=1)

    def test_when_weight_is_zero_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="weight must be positive"):
            MetricSpec(identifier="exact", kind=MetricKind.EXACT_MATCH, threshold=1, weight=0)

    def test_when_identifier_has_invalid_characters_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="metric id 'bad id'"):
            MetricSpec(identifier="bad id", kind=MetricKind.EXACT_MATCH, threshold=1, weight=1)

    def test_when_parameter_is_unknown_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="does not accept parameters: criteria"):
            MetricSpec(
                identifier="exact",
                kind=MetricKind.EXACT_MATCH,
                threshold=1,
                weight=1,
                params={"criteria": "Be accurate."},
            )

    def test_when_required_parameter_is_missing_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="requires parameter 'pattern'"):
            MetricSpec(identifier="regex", kind=MetricKind.PATTERN_MATCH, threshold=1, weight=1)

    def test_when_parameter_has_wrong_type_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="'ignoreCase' must be a boolean"):
            MetricSpec(
                identifier="regex",
                kind=MetricKind.PATTERN_MATCH,
                threshold=1,
                weight=1,
                params={"pattern": "ORD-\\d+", "ignoreCase": "yes"},
            )

    @pytest.mark.parametrize(
        "params",
        [{}, {"criteria": "Be accurate.", "evaluationSteps": ["Check the facts."]}],
    )
    def test_when_g_eval_has_not_exactly_one_criteria_source_expect_validation_error(
        self, params: dict[str, object]
    ) -> None:
        with pytest.raises(ValidationError, match="exactly one of 'criteria' or 'evaluationSteps'"):
            MetricSpec(
                identifier="accuracy",
                kind=MetricKind.G_EVAL,
                threshold=0.8,
                weight=1,
                params=params,
            )

    def test_when_pattern_is_invalid_regex_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="not a valid regular expression"):
            MetricSpec(
                identifier="regex",
                kind=MetricKind.PATTERN_MATCH,
                threshold=1,
                weight=1,
                params={"pattern": "("},
            )

    def test_when_tool_permission_has_no_tool_lists_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="requires 'allowedTools', 'deniedTools'"):
            MetricSpec(identifier="perm", kind=MetricKind.TOOL_PERMISSION, threshold=1, weight=1)

    def test_when_json_schema_is_invalid_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="not a valid JSON Schema"):
            MetricSpec(
                identifier="json",
                kind=MetricKind.JSON_CORRECTNESS,
                threshold=1,
                weight=1,
                params={"jsonSchema": {"type": "not-a-type"}},
            )


class TestScorecard:
    def test_when_judged_metrics_have_no_judge_expect_judge_required_error(self) -> None:
        with pytest.raises(JudgeRequiredError) as raised:
            Scorecard(
                judge=None,
                metrics=(a_judged_metric("acc"), a_deterministic_metric(), a_judged_metric("tone")),
            )

        assert raised.value.code == "JUDGE_REQUIRED"
        assert raised.value.origin is ErrorOrigin.USER
        assert raised.value.metric_ids == ("acc", "tone")
        assert raised.value.error_description == (
            "a judge is required by scorecard metrics: acc, tone"
        )

    def test_when_only_deterministic_metrics_have_no_judge_expect_valid_scorecard(self) -> None:
        scorecard = Scorecard(judge=None, metrics=(a_deterministic_metric(),))

        assert scorecard.judge is None

    def test_when_metric_ids_repeat_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="metric ids must be unique: exact"):
            Scorecard(judge=None, metrics=(a_deterministic_metric(), a_deterministic_metric()))

    @pytest.mark.parametrize("count", [0, MAX_SCORECARD_METRICS + 1])
    def test_when_metric_count_is_out_of_bounds_expect_validation_error(self, count: int) -> None:
        metrics = tuple(a_deterministic_metric(f"exact-{index}") for index in range(count))

        with pytest.raises(ValidationError, match="between 1 and 100 metrics"):
            Scorecard(judge=a_judge(), metrics=metrics)


class TestJudgeConfiguration:
    def test_when_model_is_blank_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="cannot be empty"):
            JudgeConfiguration(profile="judge", model=" ")
