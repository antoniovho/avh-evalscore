from typing import Protocol

from evalscore.application.commands.experiments import CreateExperimentCommand
from evalscore.domain.model.experiments.experiment import Experiment


class CreateExperimentPort(Protocol):
    """Inbound port for creating an experiment and scheduling its runs."""

    async def execute(self, command: CreateExperimentCommand) -> Experiment:
        """Validate the variants, schedule one run per variant and persist the experiment."""
        ...
