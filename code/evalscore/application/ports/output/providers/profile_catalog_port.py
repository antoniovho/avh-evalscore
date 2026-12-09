from typing import Protocol

from evalscore.application.services.catalog import (
    JudgeProfileDescriptor,
    ProfileModels,
    TargetProfileDescriptor,
)
from evalscore.domain.model.evaluations.evaluation import TargetKind


class ProfileCatalogPort(Protocol):
    """Lists configured judge and target profiles and reads their model catalogues."""

    def judge_profiles(self) -> tuple[JudgeProfileDescriptor, ...]:
        """Return the configured judge profiles without contacting any provider."""
        ...

    def target_profiles(
        self, kind: TargetKind | None = None
    ) -> tuple[TargetProfileDescriptor, ...]:
        """Return the configured target profiles, optionally of one kind."""
        ...

    async def judge_models(self, profile: str) -> ProfileModels | None:
        """Read the models of a judge profile, or ``None`` when it is not configured."""
        ...

    async def target_models(self, kind: TargetKind, profile: str) -> ProfileModels | None:
        """Read the models of a target profile, or ``None`` when it is not configured."""
        ...
