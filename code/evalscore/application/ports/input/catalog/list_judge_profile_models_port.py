from typing import Protocol

from evalscore.application.services.catalog import ProfileModels


class ListJudgeProfileModelsPort(Protocol):
    """Inbound port for reading the models of one judge profile."""

    async def execute(self, profile: str) -> ProfileModels:
        """Return the models visible to a judge profile."""
        ...
