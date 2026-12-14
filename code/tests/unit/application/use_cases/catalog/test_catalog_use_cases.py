import pytest

from evalscore.application.services.availability import AvailabilityStatus
from evalscore.application.services.catalog import ProfileModels
from evalscore.application.use_cases.catalog.list_judge_profile_models_use_case import (
    ListJudgeProfileModelsUseCase,
)
from evalscore.application.use_cases.catalog.list_target_profile_models_use_case import (
    ListTargetProfileModelsUseCase,
)
from evalscore.application.use_cases.catalog.list_target_profiles_use_case import (
    ListTargetProfilesUseCase,
)
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError

MODELS = ProfileModels("judge", AvailabilityStatus.AVAILABLE, ("gpt-4.1-mini",))


class TestCatalogUseCases:
    @pytest.fixture
    def profiles(self, mocker):
        profiles = mocker.Mock()
        profiles.judge_models = mocker.AsyncMock()
        profiles.target_models = mocker.AsyncMock()
        return profiles

    async def test_when_judge_profile_exists_expect_its_models(self, profiles) -> None:
        profiles.judge_models.return_value = MODELS

        models = await ListJudgeProfileModelsUseCase(profiles).execute("judge")

        assert models is MODELS

    async def test_when_judge_profile_is_missing_expect_not_found(self, profiles) -> None:
        profiles.judge_models.return_value = None

        with pytest.raises(EntityNotFoundError) as raised:
            await ListJudgeProfileModelsUseCase(profiles).execute("judge")

        assert str(raised.value) == "judge profile 'judge' was not found"

    async def test_when_target_profile_is_missing_expect_kind_scoped_not_found(
        self, profiles
    ) -> None:
        profiles.target_models.return_value = None

        with pytest.raises(EntityNotFoundError) as raised:
            await ListTargetProfileModelsUseCase(profiles).execute(TargetKind.HTTP, "agent")

        assert str(raised.value) == "target profile 'agent' was not found in HTTP targets."
        profiles.target_models.assert_awaited_once_with(TargetKind.HTTP, "agent")

    def test_when_target_profiles_are_filtered_expect_kind_forwarded(self, profiles) -> None:
        profiles.target_profiles.return_value = ()

        listed = ListTargetProfilesUseCase(profiles).execute(TargetKind.LITELLM)

        assert listed == ()
        profiles.target_profiles.assert_called_once_with(TargetKind.LITELLM)
