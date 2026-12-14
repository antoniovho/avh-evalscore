# coding: utf-8

from fastapi.testclient import TestClient


from avh_evalscore_server.models.health import Health  # noqa: F401


def test_get_liveness(client: TestClient):
    """Test case for get_liveness

    Liveness probe
    """

    headers = {
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/health/live",
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_get_readiness(client: TestClient):
    """Test case for get_readiness

    Readiness probe
    """

    headers = {
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/health/ready",
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200

