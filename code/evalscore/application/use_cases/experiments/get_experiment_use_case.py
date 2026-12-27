from uuid import UUID

from evalscore.application.ports.input.experiments.get_experiment_port import GetExperimentPort
from evalscore.application.ports.output.persistence.experiments import (
    experiment_repository_port,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.experiments.experiment import Experiment


class GetExperimentUseCase(GetExperimentPort):
    """Retrieve one experiment."""

    def __init__(
        self, experiment_repository: experiment_repository_port.ExperimentRepositoryPort
    ) -> None:
        self._experiment_repository = experiment_repository

    async def execute(self, experiment_id: UUID) -> Experiment:
        """Return an experiment or raise when it does not exist."""
        experiment = await self._experiment_repository.find_by_id(experiment_id)
        if experiment is None:
            raise EntityNotFoundError("experiment", str(experiment_id))
        return experiment
