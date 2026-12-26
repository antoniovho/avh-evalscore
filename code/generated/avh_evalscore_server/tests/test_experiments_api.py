# coding: utf-8

from fastapi.testclient import TestClient


from pydantic import Field  # noqa: F401
from typing import Optional  # noqa: F401
from typing_extensions import Annotated  # noqa: F401
from uuid import UUID  # noqa: F401
from avh_evalscore_server.models.create_experiment_request import CreateExperimentRequest  # noqa: F401
from avh_evalscore_server.models.error_details import ErrorDetails  # noqa: F401
from avh_evalscore_server.models.experiment import Experiment  # noqa: F401
from avh_evalscore_server.models.experiment_list_response import ExperimentListResponse  # noqa: F401
from avh_evalscore_server.models.experiment_sort_by import ExperimentSortBy  # noqa: F401
from avh_evalscore_server.models.leaderboard import Leaderboard  # noqa: F401
from avh_evalscore_server.models.sort_order import SortOrder  # noqa: F401


def test_list_experiments(client: TestClient):
    """Test case for list_experiments

    List experiments
    """
    params = [("offset", 0),     ("limit", 20),     ("order", 'DESC'),     ("sort_by", 'CREATED_AT'),     ("evaluation_id", UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d'))]
    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/experiments",
    #    headers=headers,
    #    params=params,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_create_experiment(client: TestClient):
    """Test case for create_experiment

    Create an experiment
    """
    create_experiment_request = avh_evalscore_server.CreateExperimentRequest()

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "POST",
    #    "/v1/experiments",
    #    headers=headers,
    #    json=create_experiment_request,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_get_experiment(client: TestClient):
    """Test case for get_experiment

    Get an experiment
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/experiments/{experimentId}".format(experimentId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_get_experiment_leaderboard(client: TestClient):
    """Test case for get_experiment_leaderboard

    Get the experiment leaderboard
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/experiments/{experimentId}/leaderboard".format(experimentId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200

