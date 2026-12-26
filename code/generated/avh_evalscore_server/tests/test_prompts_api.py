# coding: utf-8

from fastapi.testclient import TestClient


from pydantic import Field  # noqa: F401
from typing import Optional  # noqa: F401
from typing_extensions import Annotated  # noqa: F401
from uuid import UUID  # noqa: F401
from avh_evalscore_server.models.create_prompt_request import CreatePromptRequest  # noqa: F401
from avh_evalscore_server.models.create_prompt_version_request import CreatePromptVersionRequest  # noqa: F401
from avh_evalscore_server.models.error_details import ErrorDetails  # noqa: F401
from avh_evalscore_server.models.prompt import Prompt  # noqa: F401
from avh_evalscore_server.models.prompt_list_response import PromptListResponse  # noqa: F401
from avh_evalscore_server.models.prompt_sort_by import PromptSortBy  # noqa: F401
from avh_evalscore_server.models.prompt_version import PromptVersion  # noqa: F401
from avh_evalscore_server.models.prompt_version_list_response import PromptVersionListResponse  # noqa: F401
from avh_evalscore_server.models.sort_order import SortOrder  # noqa: F401
from avh_evalscore_server.models.update_prompt_request import UpdatePromptRequest  # noqa: F401


def test_list_prompts(client: TestClient):
    """Test case for list_prompts

    List prompts
    """
    params = [("offset", 0),     ("limit", 20),     ("order", 'DESC'),     ("sort_by", 'UPDATED_AT'),     ("name", 'support')]
    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/prompts",
    #    headers=headers,
    #    params=params,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_create_prompt(client: TestClient):
    """Test case for create_prompt

    Create a prompt
    """
    create_prompt_request = avh_evalscore_server.CreatePromptRequest()

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "POST",
    #    "/v1/prompts",
    #    headers=headers,
    #    json=create_prompt_request,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_get_prompt(client: TestClient):
    """Test case for get_prompt

    Get a prompt
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/prompts/{promptId}".format(promptId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_update_prompt(client: TestClient):
    """Test case for update_prompt

    Update a prompt
    """
    update_prompt_request = avh_evalscore_server.UpdatePromptRequest()

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "PATCH",
    #    "/v1/prompts/{promptId}".format(promptId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #    json=update_prompt_request,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_list_prompt_versions(client: TestClient):
    """Test case for list_prompt_versions

    List prompt versions
    """
    params = [("offset", 0),     ("limit", 20),     ("order", 'DESC')]
    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/prompts/{promptId}/versions".format(promptId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #    params=params,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_create_prompt_version(client: TestClient):
    """Test case for create_prompt_version

    Create a prompt version
    """
    create_prompt_version_request = avh_evalscore_server.CreatePromptVersionRequest()

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "POST",
    #    "/v1/prompts/{promptId}/versions".format(promptId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d')),
    #    headers=headers,
    #    json=create_prompt_version_request,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200


def test_get_prompt_version(client: TestClient):
    """Test case for get_prompt_version

    Get a prompt version
    """

    headers = {
        "Authorization": "Bearer special-key",
    }
    # uncomment below to make a request
    #response = client.request(
    #    "GET",
    #    "/v1/prompts/{promptId}/versions/{version}".format(promptId=UUID('38400000-8cf0-11bd-b23e-10b96e4ef00d'), version=2),
    #    headers=headers,
    #)

    # uncomment below to assert the status code of the HTTP response
    #assert response.status_code == 200

