from dataclasses import replace

import pytest

from evalscore.application.services.availability import AvailabilityStatus, ModelAvailability
from evalscore.application.services.catalog import ProfileModels
from evalscore.domain.model.evaluations.evaluation import (
    TargetConfiguration,
    TargetKind,
)
from evalscore.infrastructure.adapters.output.providers.availability_adapter import (
    ProviderAvailabilityAdapter,
)
from tests.mothers.evaluations import a_deterministic_metric, a_scorecard
from tests.mothers.providers import _evaluation


class TestProviderAvailabilityAdapter:
    @pytest.fixture
    def catalog(self, mocker):
        catalog = mocker.Mock()
        catalog.judge_models = mocker.AsyncMock()
        catalog.target_models = mocker.AsyncMock()
        return catalog

    @pytest.mark.parametrize(
        ("models", "status", "detail"),
        [
            (
                ProfileModels("judge", AvailabilityStatus.AVAILABLE, ("openai/gpt-4.1-mini",)),
                AvailabilityStatus.AVAILABLE,
                None,
            ),
            (
                ProfileModels("judge", AvailabilityStatus.AVAILABLE, ("other",)),
                AvailabilityStatus.UNAVAILABLE,
                "the model is not available to this profile",
            ),
            (
                ProfileModels("judge", AvailabilityStatus.UNKNOWN, detail="no catalogue"),
                AvailabilityStatus.UNKNOWN,
                "no catalogue",
            ),
            (None, AvailabilityStatus.UNAVAILABLE, "judge profile 'judge' is not configured"),
        ],
        ids=["visible", "not-visible", "unknown", "missing-profile"],
    )
    async def test_when_http_target_is_checked_expect_only_judge_availability(
        self, catalog, models, status, detail
    ) -> None:
        catalog.judge_models.return_value = models

        availability = await ProviderAvailabilityAdapter(catalog).check(_evaluation())

        assert availability.checks == (
            ModelAvailability("judge", "judge", "openai/gpt-4.1-mini", status, detail),
        )
        catalog.target_models.assert_not_awaited()

    async def test_when_target_is_model_backed_expect_target_checked_with_ollama_latest_tag(
        self, catalog
    ) -> None:
        catalog.judge_models.return_value = ProfileModels(
            "judge", AvailabilityStatus.AVAILABLE, ("openai/gpt-4.1-mini",)
        )
        catalog.target_models.return_value = ProfileModels(
            "runtime", AvailabilityStatus.AVAILABLE, ("llama3.1:latest",)
        )
        evaluation = replace(
            _evaluation(),
            target=TargetConfiguration(
                kind=TargetKind.AILLM_RUNTIME, profile="runtime", model="llama3.1"
            ),
        )

        availability = await ProviderAvailabilityAdapter(catalog).check(evaluation)

        catalog.target_models.assert_awaited_once_with(TargetKind.AILLM_RUNTIME, "runtime")
        assert [check.status for check in availability.checks] == [
            AvailabilityStatus.AVAILABLE,
            AvailabilityStatus.AVAILABLE,
        ]

    async def test_when_target_profile_is_missing_expect_contextual_unavailable_target(
        self, catalog
    ) -> None:
        catalog.judge_models.return_value = ProfileModels(
            "judge", AvailabilityStatus.AVAILABLE, ("openai/gpt-4.1-mini",)
        )
        catalog.target_models.return_value = None
        evaluation = replace(
            _evaluation(),
            target=TargetConfiguration(kind=TargetKind.LITELLM, profile="gw", model="m"),
        )

        availability = await ProviderAvailabilityAdapter(catalog).check(evaluation)

        assert availability.checks[1].detail == "LITELLM target profile 'gw' is not configured"

    async def test_when_scorecard_has_no_judge_expect_judge_not_checked(self, catalog) -> None:
        evaluation = _evaluation(a_scorecard(a_deterministic_metric()))

        availability = await ProviderAvailabilityAdapter(catalog).check(evaluation)

        assert availability.checks == ()
        catalog.judge_models.assert_not_awaited()
