# coding: utf-8

from fastapi.testclient import TestClient


from pydantic import Field  # noqa: F401
from typing import Optional  # noqa: F401
from typing_extensions import Annotated  # noqa: F401
from uuid import UUID  # noqa: F401
from avh_evalscore_server.models.create_optimization_experiment_request import CreateOptimizationExperimentRequest  # noqa: F401
from avh_evalscore_server.models.create_prompt_optimization_request import CreatePromptOptimizationRequest  # noqa: F401
from avh_evalscore_server.models.error_details import ErrorDetails  # noqa: F401
from avh_evalscore_server.models.experiment import Experiment  # noqa: F401
from avh_evalscore_server.models.prompt_optimization import PromptOptimization  # noqa: F401
from avh_evalscore_server.models.prompt_optimization_list_response import PromptOptimizationListResponse  # noqa: F401
from avh_evalscore_server.models.sort_order import SortOrder  # noqa: F401


def test_list_prompt_optimizations(client: TestClient):
    """Test case for list_prompt_optimizations

    List prompt optimizations
    """
    params = [("offset", 0),     ("limit", 20),     ("order", 'DESC'),     ("evaluation_id", UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d'))]
    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/prompt-optimizations",
    #    headers=headers,
    #    params=params,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_create_prompt_optimization(client: TestClient):
    """Test case for create_prompt_optimization

    Queue prompt optimization
    """
    create_prompt_optimization_request = avh_evalscore_server.CreatePromptOptimizationRequest()

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "POST",
    #    "/v1/prompt-optimizations",
    #    headers=headers,
    #    json=create_prompt_optimization_request,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_get_prompt_optimization(client: TestClient):
    """Test case for get_prompt_optimization

    Get prompt optimization
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/prompt-optimizations/{optimizationId}".format(optimizationId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_create_optimization_experiment(client: TestClient):
    """Test case for create_optimization_experiment

    Compare base prompt and candidates
    """
    create_optimization_experiment_request = avh_evalscore_server.CreateOptimizationExperimentRequest()

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "POST",
    #    "/v1/prompt-optimizations/{optimizationId}/experiments".format(optimizationId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #    json=create_optimization_experiment_request,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200

