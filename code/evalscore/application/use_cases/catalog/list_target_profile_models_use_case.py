from evalscore.application.ports.input.catalog.list_target_profile_models_port import (
    ListTargetProfileModelsPort,
)
from evalscore.application.ports.output.providers.profile_catalog_port import ProfileCatalogPort
from evalscore.application.services.catalog import ProfileModels
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class ListTargetProfileModelsUseCase(ListTargetProfileModelsPort):
    """Read the live model catalogue of one target profile."""

    def __init__(self, profiles: ProfileCatalogPort) -> None:
        self._profiles = profiles

    async def execute(self, kind: TargetKind, profile: str) -> ProfileModels:
        """Return the models visible to a target profile."""
        models = await self._profiles.target_models(kind, profile)
        if models is None:
            raise EntityNotFoundError("target profile", profile, scope=f"{kind.value} targets")
        return models
