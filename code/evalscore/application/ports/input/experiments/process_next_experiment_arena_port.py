from typing import Protocol

from evalscore.domain.model.experiments.experiment import Experiment


class ProcessNextExperimentArenaPort(Protocol):
    """Inbound port for judging one pending experiment arena."""

    async def execute(self, _: None = None) -> Experiment | None:
        """Claim and judge one pending arena when available."""
        ...
