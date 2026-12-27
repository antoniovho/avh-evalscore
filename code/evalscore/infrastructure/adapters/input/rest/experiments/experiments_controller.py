"""Controller implementing the generated experiments API."""

from avh_evalscore_server.apis.experiments_api_base import BaseExperimentsApi

from evalscore.application.ports.input.experiments.create_experiment_port import (
    CreateExperimentPort,
)
from evalscore.application.ports.input.experiments.get_experiment_leaderboard_port import (
    GetExperimentLeaderboardPort,
)
from evalscore.application.ports.input.experiments.get_experiment_port import GetExperimentPort
from evalscore.application.ports.input.experiments.list_experiments_port import (
    ListExperimentsPort,
)
from evalscore.bootstrap.container import get_injector
from evalscore.infrastructure.adapters.input.rest.experiments.experiment_mapper import (
    ExperimentRestMapper,
)


class ExperimentsController(BaseExperimentsApi):
    """Delegate generated experiment endpoints to experiment use cases."""

    def __init__(self) -> None:
        injector = get_injector()
        self._create = injector.inject(CreateExperimentPort)
        self._get = injector.inject(GetExperimentPort)
        self._list = injector.inject(ListExperimentsPort)
        self._leaderboard = injector.inject(GetExperimentLeaderboardPort)

    async def list_experiments(self, offset, limit, order, sort_by, evaluation_id):
        query = ExperimentRestMapper.to_list_experiments_query(
            offset, limit, order, sort_by, evaluation_id
        )
        return ExperimentRestMapper.to_experiment_page(await self._list.execute(query))

    async def create_experiment(self, create_experiment_request):
        command = ExperimentRestMapper.to_create_experiment_command(create_experiment_request)
        return ExperimentRestMapper.to_experiment(await self._create.execute(command))

    async def get_experiment(
        self,
        experimentId,  # NOSONAR
    ):
        return ExperimentRestMapper.to_experiment(await self._get.execute(experimentId))

    async def get_experiment_leaderboard(
        self,
        experimentId,  # NOSONAR
    ):
        leaderboard = await self._leaderboard.execute(experimentId)
        return ExperimentRestMapper.to_leaderboard(leaderboard)
