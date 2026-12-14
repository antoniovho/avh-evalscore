from evalscore.application.ports.input.catalog.list_judge_profile_models_port import (
    ListJudgeProfileModelsPort,
)
from evalscore.application.ports.output.providers.profile_catalog_port import ProfileCatalogPort
from evalscore.application.services.catalog import ProfileModels
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class ListJudgeProfileModelsUseCase(ListJudgeProfileModelsPort):
    """Read the live model catalogue of one judge profile."""

    def __init__(self, profiles: ProfileCatalogPort) -> None:
        self._profiles = profiles

    async def execute(self, profile: str) -> ProfileModels:
        """Return the models visible to a judge profile."""
        models = await self._profiles.judge_models(profile)
        if models is None:
            raise EntityNotFoundError("judge profile", profile)
        return models
