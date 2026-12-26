import pytest

from evalscore.application.services.availability import AvailabilityStatus
from evalscore.application.services.catalog import ProfileModels
from evalscore.application.services.prompts import RemotePrompt
from evalscore.application.use_cases.catalog.get_target_profile_prompt_use_case import (
    GetTargetProfilePromptUseCase,
)
from evalscore.application.use_cases.catalog.list_judge_profile_models_use_case import (
    ListJudgeProfileModelsUseCase,
)
from evalscore.application.use_cases.catalog.list_target_profile_models_use_case import (
    ListTargetProfileModelsUseCase,
)
from evalscore.application.use_cases.catalog.list_target_profile_prompts_use_case import (
    ListTargetProfilePromptsUseCase,
)
from evalscore.application.use_cases.catalog.list_target_profiles_use_case import (
    ListTargetProfilesUseCase,
)
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from tests.mothers.prompts import StubRemotePromptRegistry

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


class TestTargetProfilePromptUseCases:
    async def test_when_profile_has_prompt_registry_expect_its_prompts(self) -> None:
        prompts = await ListTargetProfilePromptsUseCase(StubRemotePromptRegistry()).execute(
            TargetKind.LITELLM, "openai"
        )

        assert prompts.profile == "openai"

    async def test_when_kind_has_no_prompt_registry_expect_not_found(self) -> None:
        with pytest.raises(EntityNotFoundError, match="target profile"):
            await ListTargetProfilePromptsUseCase(StubRemotePromptRegistry()).execute(
                TargetKind.HTTP, "agent-api"
            )

    async def test_when_prompt_exists_expect_registry_prompt(self) -> None:
        remote = RemotePrompt("openai", "support-agent", 1)
        registry = StubRemotePromptRegistry({"support-agent": remote})

        prompt = await GetTargetProfilePromptUseCase(registry).execute(
            TargetKind.LITELLM, "openai", "support-agent"
        )

        assert prompt is remote

    async def test_when_prompt_id_is_invalid_expect_validation_error_without_lookup(
        self,
    ) -> None:
        registry = StubRemotePromptRegistry()

        with pytest.raises(ValidationError, match="not a valid prompt identifier"):
            await GetTargetProfilePromptUseCase(registry).execute(
                TargetKind.LITELLM, "openai", "../secrets"
            )

        assert registry.requested == []
