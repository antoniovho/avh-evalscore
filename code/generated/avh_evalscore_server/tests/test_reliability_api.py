# coding: utf-8

from fastapi.testclient import TestClient


from pydantic import Field  # noqa: F401
from typing import Any, Optional  # noqa: F401
from typing_extensions import Annotated  # noqa: F401
from uuid import UUID  # noqa: F401
from avh_evalscore_server.models.annotation import Annotation  # noqa: F401
from avh_evalscore_server.models.annotation_request import AnnotationRequest  # noqa: F401
from avh_evalscore_server.models.error_details import ErrorDetails  # noqa: F401
from avh_evalscore_server.models.run_calibration import RunCalibration  # noqa: F401
from avh_evalscore_server.models.run_reliability import RunReliability  # noqa: F401


def test_get_evaluation_run_reliability(client: TestClient):
    """Test case for get_evaluation_run_reliability

    Get run reliability
    """
    params = [("k", 1)]
    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/evaluation-runs/{runId}/reliability".format(runId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #    params=params,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_get_evaluation_run_calibration(client: TestClient):
    """Test case for get_evaluation_run_calibration

    Get judge calibration
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/evaluation-runs/{runId}/calibration".format(runId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_get_result_annotation(client: TestClient):
    """Test case for get_result_annotation

    Get a human annotation
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}".format(runId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d'), resultId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d'), metricId='metric_id_example'),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_set_result_annotation(client: TestClient):
    """Test case for set_result_annotation

    Replace a human annotation
    """
    annotation_request = avh_evalscore_server.AnnotationRequest()

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "PUT",
    #    "/v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}".format(runId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d'), resultId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d'), metricId='metric_id_example'),
    #    headers=headers,
    #    json=annotation_request,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_delete_result_annotation(client: TestClient):
    """Test case for delete_result_annotation

    Delete a human annotation
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "DELETE",
    #    "/v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}".format(runId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d'), resultId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d'), metricId='metric_id_example'),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200

