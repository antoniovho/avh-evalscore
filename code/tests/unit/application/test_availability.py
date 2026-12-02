import pytest

from evalscore.application.services.availability import (
    AvailabilityStatus,
    EvaluationAvailability,
    ModelAvailability,
)
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin
from evalscore.domain.model.exceptions.evaluation_configuration_unavailable_error import (
    EvaluationConfigurationUnavailableError,
)


class TestEvaluationAvailability:
    def test_when_only_available_or_unknown_checks_exist_expect_configuration_allowed(self) -> None:
        availability = EvaluationAvailability(
            checks=(
                ModelAvailability(
                    "judge", "judge-profile", "judge-model", AvailabilityStatus.AVAILABLE
                ),
                ModelAvailability(
                    "target", "target-profile", "target-model", AvailabilityStatus.UNKNOWN
                ),
            )
        )

        availability.require_available()

    def test_when_a_check_is_unavailable_expect_actionable_domain_error(self) -> None:
        availability = EvaluationAvailability(
            checks=(
                ModelAvailability(
                    "judge",
                    "judge-profile",
                    "judge-model",
                    AvailabilityStatus.UNAVAILABLE,
                    "not visible to the virtual key",
                ),
            )
        )

        with pytest.raises(EvaluationConfigurationUnavailableError, match="judge-model") as raised:
            availability.require_available()

        assert raised.value.code == "EVALUATION_CONFIGURATION_UNAVAILABLE"
        assert raised.value.origin is ErrorOrigin.PROVIDER
