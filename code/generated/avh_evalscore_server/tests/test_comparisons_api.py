# coding: utf-8

from fastapi.testclient import TestClient


from pydantic import Field  # noqa: F401
from typing import Any, Optional  # noqa: F401
from typing_extensions import Annotated  # noqa: F401
from uuid import UUID  # noqa: F401
from avh_evalscore_server.models.error_details import ErrorDetails  # noqa: F401
from avh_evalscore_server.models.evaluation_baseline import EvaluationBaseline  # noqa: F401
from avh_evalscore_server.models.gate_policy import GatePolicy  # noqa: F401
from avh_evalscore_server.models.gate_policy_request import GatePolicyRequest  # noqa: F401
from avh_evalscore_server.models.gate_verdict import GateVerdict  # noqa: F401
from avh_evalscore_server.models.run_comparison import RunComparison  # noqa: F401
from avh_evalscore_server.models.set_evaluation_baseline_request import SetEvaluationBaselineRequest  # noqa: F401


def test_get_evaluation_baseline(client: TestClient):
    """Test case for get_evaluation_baseline

    Get the evaluation baseline
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/evaluations/{evaluationId}/baseline".format(evaluationId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_set_evaluation_baseline(client: TestClient):
    """Test case for set_evaluation_baseline

    Set the evaluation baseline
    """
    set_evaluation_baseline_request = avh_evalscore_server.SetEvaluationBaselineRequest()

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "PUT",
    #    "/v1/evaluations/{evaluationId}/baseline".format(evaluationId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #    json=set_evaluation_baseline_request,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_delete_evaluation_baseline(client: TestClient):
    """Test case for delete_evaluation_baseline

    Clear the evaluation baseline
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "DELETE",
    #    "/v1/evaluations/{evaluationId}/baseline".format(evaluationId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_get_evaluation_gate_policy(client: TestClient):
    """Test case for get_evaluation_gate_policy

    Get the evaluation gate policy
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/evaluations/{evaluationId}/gate-policy".format(evaluationId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_set_evaluation_gate_policy(client: TestClient):
    """Test case for set_evaluation_gate_policy

    Set the evaluation gate policy
    """
    gate_policy_request = avh_evalscore_server.GatePolicyRequest()

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "PUT",
    #    "/v1/evaluations/{evaluationId}/gate-policy".format(evaluationId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #    json=gate_policy_request,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_delete_evaluation_gate_policy(client: TestClient):
    """Test case for delete_evaluation_gate_policy

    Delete the evaluation gate policy
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "DELETE",
    #    "/v1/evaluations/{evaluationId}/gate-policy".format(evaluationId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_compare_evaluation_run(client: TestClient):
    """Test case for compare_evaluation_run

    Compare a run with a baseline
    """
    params = [("baseline_run_id", UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d'))]
    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/evaluation-runs/{runId}/comparison".format(runId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #    params=params,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_get_evaluation_run_gate(client: TestClient):
    """Test case for get_evaluation_run_gate

    Evaluate the gate for a run
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/evaluation-runs/{runId}/gate".format(runId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200

