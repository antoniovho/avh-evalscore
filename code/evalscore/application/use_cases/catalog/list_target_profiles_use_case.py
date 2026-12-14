from evalscore.application.ports.input.catalog.list_target_profiles_port import (
    ListTargetProfilesPort,
)
from evalscore.application.ports.output.providers.profile_catalog_port import ProfileCatalogPort
from evalscore.application.services.catalog import TargetProfileDescriptor
from evalscore.domain.model.evaluations.evaluation import TargetKind


class ListTargetProfilesUseCase(ListTargetProfilesPort):
    """List target profiles without contacting providers."""

    def __init__(self, profiles: ProfileCatalogPort) -> None:
        self._profiles = profiles

    def execute(self, kind: TargetKind | None = None) -> tuple[TargetProfileDescriptor, ...]:
        """Return the configured target profiles, optionally of one kind."""
        return self._profiles.target_profiles(kind)
