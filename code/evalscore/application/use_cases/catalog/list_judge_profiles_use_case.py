from evalscore.application.ports.input.catalog.list_judge_profiles_port import ListJudgeProfilesPort
from evalscore.application.ports.output.providers.profile_catalog_port import ProfileCatalogPort
from evalscore.application.services.catalog import JudgeProfileDescriptor


class ListJudgeProfilesUseCase(ListJudgeProfilesPort):
    """List judge profiles without contacting providers."""

    def __init__(self, profiles: ProfileCatalogPort) -> None:
        self._profiles = profiles

    def execute(self) -> tuple[JudgeProfileDescriptor, ...]:
        """Return the configured judge profiles."""
        return self._profiles.judge_profiles()
