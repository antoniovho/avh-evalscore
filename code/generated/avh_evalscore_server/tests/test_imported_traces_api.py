# coding: utf-8

from fastapi.testclient import TestClient


from pydantic import Field  # noqa: F401
from typing import Optional  # noqa: F401
from typing_extensions import Annotated  # noqa: F401
from uuid import UUID  # noqa: F401
from avh_evalscore_server.models.error_details import ErrorDetails  # noqa: F401
from avh_evalscore_server.models.evaluation_run import EvaluationRun  # noqa: F401
from avh_evalscore_server.models.import_traces_request import ImportTracesRequest  # noqa: F401
from avh_evalscore_server.models.import_traces_response import ImportTracesResponse  # noqa: F401
from avh_evalscore_server.models.imported_trace import ImportedTrace  # noqa: F401
from avh_evalscore_server.models.imported_trace_list_response import ImportedTraceListResponse  # noqa: F401
from avh_evalscore_server.models.schedule_trace_run_request import ScheduleTraceRunRequest  # noqa: F401


def test_list_imported_traces(client: TestClient):
    """Test case for list_imported_traces

    list Imported Traces
    """
    params = [("offset", 0),     ("limit", 20),     ("trace_id", 'trace_id_example'),     ("session_id", 'session_id_example')]
    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/traces",
    #    headers=headers,
    #    params=params,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_import_traces(client: TestClient):
    """Test case for import_traces

    import Traces
    """
    import_traces_request = avh_evalscore_server.ImportTracesRequest()

    headers = {
        "Authorization": "Bearer special-key",
        "ingestionKey": "special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "POST",
    #    "/v1/traces",
    #    headers=headers,
    #    json=import_traces_request,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_get_imported_trace(client: TestClient):
    """Test case for get_imported_trace

    get Imported Trace
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/traces/{traceId}".format(traceId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_schedule_trace_run(client: TestClient):
    """Test case for schedule_trace_run

    schedule Trace Run
    """
    schedule_trace_run_request = avh_evalscore_server.ScheduleTraceRunRequest()

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "POST",
    #    "/v1/evaluations/{evaluationId}/trace-runs".format(evaluationId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #    json=schedule_trace_run_request,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200

