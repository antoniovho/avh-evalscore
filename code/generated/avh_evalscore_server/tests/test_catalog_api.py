# coding: utf-8

from fastapi.testclient import TestClient


from pydantic import Field  # noqa: F401
from typing import Optional  # noqa: F401
from typing_extensions import Annotated  # noqa: F401
from avh_evalscore_server.models.error_details import ErrorDetails  # noqa: F401
from avh_evalscore_server.models.judge_profile_catalog import JudgeProfileCatalog  # noqa: F401
from avh_evalscore_server.models.metric_catalog import MetricCatalog  # noqa: F401
from avh_evalscore_server.models.profile_models import ProfileModels  # noqa: F401
from avh_evalscore_server.models.target_kind import TargetKind  # noqa: F401
from avh_evalscore_server.models.target_profile_catalog import TargetProfileCatalog  # noqa: F401


def test_list_catalog_metrics(client: TestClient):
    """Test case for list_catalog_metrics

    List supported metrics
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/catalog/metrics",
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_list_judge_profiles(client: TestClient):
    """Test case for list_judge_profiles

    List judge profiles
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/catalog/judge-profiles",
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_list_judge_profile_models(client: TestClient):
    """Test case for list_judge_profile_models

    List judge profile models
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/catalog/judge-profiles/{profileName}/models".format(profileName='profile_name_example'),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_list_target_profiles(client: TestClient):
    """Test case for list_target_profiles

    List target profiles
    """
    params = [("kind", avh_evalscore_server.TargetKind())]
    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/catalog/target-profiles",
    #    headers=headers,
    #    params=params,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_list_target_profile_models(client: TestClient):
    """Test case for list_target_profile_models

    List target profile models
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/catalog/target-profiles/{targetKind}/{profileName}/models".format(targetKind=avh_evalscore_server.TargetKind(), profileName='profile_name_example'),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200

