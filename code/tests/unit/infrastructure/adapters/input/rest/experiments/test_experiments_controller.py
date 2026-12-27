from unittest.mock import AsyncMock, Mock

import pytest

from evalscore.application.ports.input.experiments.create_experiment_port import (
    CreateExperimentPort,
)
from evalscore.application.ports.input.experiments.get_experiment_leaderboard_port import (
    GetExperimentLeaderboardPort,
)
from evalscore.application.ports.input.experiments.get_experiment_port import GetExperimentPort
from evalscore.application.ports.input.experiments.list_experiments_port import ListExperimentsPort
from evalscore.application.queries.experiments import ExperimentPage
from evalscore.infrastructure.adapters.input.rest.experiments import experiments_controller
from tests.mothers.experiments import an_experiment


@pytest.fixture
def controller(monkeypatch, mocker):
    experiment = an_experiment()
    ports = {
        CreateExperimentPort: Mock(execute=AsyncMock(return_value=experiment)),
        GetExperimentPort: Mock(execute=AsyncMock(return_value=experiment)),
        ListExperimentsPort: Mock(
            execute=AsyncMock(return_value=ExperimentPage((experiment,), 0, 20, 1))
        ),
        GetExperimentLeaderboardPort: Mock(execute=AsyncMock()),
    }
    monkeypatch.setattr(
        experiments_controller,
        "get_injector",
        lambda: mocker.Mock(inject=lambda port: ports[port]),
    )
    return experiments_controller.ExperimentsController(), ports


async def test_experiments_controller_lists_and_gets_experiment(controller) -> None:
    instance, ports = controller
    response = await instance.list_experiments(None, None, None, None, None)
    assert response.pagination.total == 1
    detail = await instance.get_experiment("00000000-0000-0000-0000-0000000000e1")
    assert detail.name == "Model bake-off"
    ports[ListExperimentsPort].execute.assert_awaited_once()
    ports[GetExperimentPort].execute.assert_awaited_once()
