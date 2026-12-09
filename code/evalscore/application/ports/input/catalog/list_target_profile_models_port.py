from typing import Protocol

from evalscore.application.services.catalog import ProfileModels
from evalscore.domain.model.evaluations.evaluation import TargetKind


class ListTargetProfileModelsPort(Protocol):
    """Inbound port for reading the models of one target profile."""

    async def execute(self, kind: TargetKind, profile: str) -> ProfileModels:
        """Return the models visible to a target profile."""
        ...
