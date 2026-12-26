from typing import Protocol
from uuid import UUID

from evalscore.domain.model.experiments.experiment import Experiment


class GetExperimentPort(Protocol):
    """Inbound port for retrieving one experiment."""

    async def execute(self, experiment_id: UUID) -> Experiment:
        """Return the requested experiment."""
        ...
