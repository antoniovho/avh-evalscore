import pytest

from evalscore.domain.model.evaluations.evaluation import (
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
