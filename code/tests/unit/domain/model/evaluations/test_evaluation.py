import pytest

from evalscore.domain.model.evaluations.evaluation import (
    DeepEvalMetricKind,
    EvaluatorConfiguration,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError


class TestTargetConfiguration:
    def test_when_litellm_target_has_no_model_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="requires a model"):
            TargetConfiguration(kind=TargetKind.LITELLM, profile="openai")

    def test_when_http_target_has_model_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="cannot define a model"):
            TargetConfiguration(kind=TargetKind.HTTP, profile="agent-api", model="ignored")


class TestEvaluatorConfiguration:
    def test_when_threshold_is_above_one_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="between zero and one"):
            EvaluatorConfiguration(
                profile="openai",
                model="openai/gpt-4.1-mini",
                criteria="The answer is accurate.",
                metric=DeepEvalMetricKind.G_EVAL,
                threshold=1.01,
            )

    def test_when_g_eval_has_blank_criteria_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="requires criteria"):
            EvaluatorConfiguration(
                profile="openai",
                model="openai/gpt-4.1-mini",
                criteria=" ",
                metric=DeepEvalMetricKind.G_EVAL,
                threshold=0.8,
            )
