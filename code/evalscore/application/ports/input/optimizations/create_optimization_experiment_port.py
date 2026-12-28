from typing import Protocol

from evalscore.application.commands.optimizations import CreateOptimizationExperimentCommand
from evalscore.domain.model.experiments.experiment import Experiment


class CreateOptimizationExperimentPort(Protocol):
    async def execute(self, value: CreateOptimizationExperimentCommand) -> Experiment: ...
