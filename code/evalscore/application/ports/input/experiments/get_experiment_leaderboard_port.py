from typing import Protocol
from uuid import UUID

from evalscore.domain.model.experiments.leaderboard import Leaderboard


class GetExperimentLeaderboardPort(Protocol):
    """Inbound port for ranking the variants of a finished experiment."""

    async def execute(self, experiment_id: UUID) -> Leaderboard:
        """Return the statistical leaderboard of a finished experiment."""
        ...
