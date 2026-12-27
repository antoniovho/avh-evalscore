from evalscore.application.ports.input.experiments.list_experiments_port import (
    ListExperimentsPort,
)
from evalscore.application.ports.output.persistence.experiments import (
    experiment_repository_port,
)
from evalscore.application.queries.experiments import ExperimentPage, ListExperimentsQuery


class ListExperimentsUseCase(ListExperimentsPort):
    """List experiments."""

    def __init__(
        self, experiment_repository: experiment_repository_port.ExperimentRepositoryPort
    ) -> None:
        self._experiment_repository = experiment_repository

    async def execute(self, query: ListExperimentsQuery) -> ExperimentPage:
        """Return one page of persisted experiments."""
        return await self._experiment_repository.find_page(query)
