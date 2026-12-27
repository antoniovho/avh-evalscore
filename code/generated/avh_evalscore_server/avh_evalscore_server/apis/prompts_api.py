# coding: utf-8

from typing import Dict, List  # noqa: F401
import importlib
import pkgutil

from avh_evalscore_server.apis.prompts_api_base import BasePromptsApi
import avh_evalscore_server.impl

from fastapi import (  # noqa: F401
    APIRouter,
    Body,
    Cookie,
    Depends,
    Form,
    Header,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
    Security,
    status,
)
from avh_evalscore_server.models.extra_models import TokenModel  # noqa: F401
from pydantic import Field
from typing import Optional
from typing_extensions import Annotated
from pydantic import Field
from typing import Optional
from typing_extensions import Annotated
from uuid import UUID
from avh_evalscore_server.models.create_prompt_request import CreatePromptRequest
from avh_evalscore_server.models.create_prompt_version_request import CreatePromptVersionRequest
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.prompt import Prompt
from avh_evalscore_server.models.prompt_list_response import PromptListResponse
from avh_evalscore_server.models.prompt_sort_by import PromptSortBy
from avh_evalscore_server.models.prompt_version import PromptVersion
from avh_evalscore_server.models.prompt_version_list_response import PromptVersionListResponse
from avh_evalscore_server.models.sort_order import SortOrder
from avh_evalscore_server.models.update_prompt_request import UpdatePromptRequest
from avh_evalscore_server.security_api import get_token_bearerAuth

router = APIRouter()

ns_pkg = avh_evalscore_server.impl
for _, name, _ in pkgutil.iter_modules(ns_pkg.__path__, ns_pkg.__name__ + "."):
    importlib.import_module(name)

@router.get(
    "/v1/prompts",
    responses={
        200: {
            "description": "Prompts",
            "model": PromptListResponse,
        },
        400: {
            "description": "The request is invalid.",
            "model": ErrorDetails,
        },
        401: {
            "description": "Authentication is required or failed.",
            "model": ErrorDetails,
        },
        422: {
            "description": "The request is syntactically valid but violates a domain rule.",
            "model": ErrorDetails,
        },
        500: {
            "description": "An unexpected server error occurred.",
            "model": ErrorDetails,
        },
    },
    response_model_by_alias=True,
    status_code=200,
    tags=["Prompts"],
    summary="List prompts",
)
async def list_prompts(
    offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")] = Query(0, description="Number of records to skip.", alias="offset", ge=0),
    limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")] = Query(20, description="Maximum records to return.", alias="limit", ge=1, le=100),
    order: Annotated[Optional[SortOrder], Field(description="Direction applied to the selected sort field.")] = Query('DESC', description="Direction applied to the selected sort field.", alias="order"),
    sort_by: Annotated[Optional[PromptSortBy], Field(description="Field used to sort prompts.")] = Query('UPDATED_AT', description="Field used to sort prompts.", alias="sortBy"),
    name: Annotated[Optional[Annotated[str, Field(strict=True, min_length=1, max_length=255)]], Field(description="Case-insensitive substring filter applied to prompt names.")]
 = Query(None, description="Case-insensitive substring filter applied to prompt names.", alias="name", min_length=1, max_length=255, examples=["support"]),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> PromptListResponse:
    """Returns a paginated list of prompts in the local registry."""
    
    if not BasePromptsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BasePromptsApi.subclasses[0]().list_prompts(offset, limit, order, sort_by, name)

@router.post(
    "/v1/prompts",
    responses={
        201: {
            "description": "Prompt created",
            "model": Prompt,
        },
        400: {
            "description": "The request is invalid.",
            "model": ErrorDetails,
        },
        401: {
            "description": "Authentication is required or failed.",
            "model": ErrorDetails,
        },
        409: {
            "description": "The operation conflicts with the current state of the resource.",
            "model": ErrorDetails,
        },
        422: {
            "description": "The request is syntactically valid but violates a domain rule.",
            "model": ErrorDetails,
        },
        500: {
            "description": "An unexpected server error occurred.",
            "model": ErrorDetails,
        },
    },
    response_model_by_alias=True,
    status_code=201,
    tags=["Prompts"],
    summary="Create a prompt",
)
async def create_prompt(
    create_prompt_request: CreatePromptRequest = Body(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> Prompt:
    """Creates a prompt with a unique name and its immutable version 1."""
    
    if not BasePromptsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BasePromptsApi.subclasses[0]().create_prompt(create_prompt_request)

@router.get(
    "/v1/prompts/{promptId}",
    responses={
        200: {
            "description": "Prompt",
            "model": Prompt,
        },
        401: {
            "description": "Authentication is required or failed.",
            "model": ErrorDetails,
        },
        404: {
            "description": "The requested resource was not found.",
            "model": ErrorDetails,
        },
        422: {
            "description": "The request is syntactically valid but violates a domain rule.",
            "model": ErrorDetails,
        },
        500: {
            "description": "An unexpected server error occurred.",
            "model": ErrorDetails,
        },
    },
    response_model_by_alias=True,
    status_code=200,
    tags=["Prompts"],
    summary="Get a prompt",
)
async def get_prompt(
    promptId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt.")]
 = Path(..., description="UUID of the prompt."),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> Prompt:
    """Returns the metadata and latest version number of a prompt."""
    
    if not BasePromptsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BasePromptsApi.subclasses[0]().get_prompt(promptId)

@router.patch(
    "/v1/prompts/{promptId}",
    responses={
        200: {
            "description": "Prompt updated",
            "model": Prompt,
        },
        400: {
            "description": "The request is invalid.",
            "model": ErrorDetails,
        },
        401: {
            "description": "Authentication is required or failed.",
            "model": ErrorDetails,
        },
        404: {
            "description": "The requested resource was not found.",
            "model": ErrorDetails,
        },
        409: {
            "description": "The operation conflicts with the current state of the resource.",
            "model": ErrorDetails,
        },
        422: {
            "description": "The request is syntactically valid but violates a domain rule.",
            "model": ErrorDetails,
        },
        500: {
            "description": "An unexpected server error occurred.",
            "model": ErrorDetails,
        },
    },
    response_model_by_alias=True,
    status_code=200,
    tags=["Prompts"],
    summary="Update a prompt",
)
async def update_prompt(
    promptId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt.")]
 = Path(..., description="UUID of the prompt."),
    update_prompt_request: UpdatePromptRequest = Body(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> Prompt:
    """Updates the name or description of a prompt. Versions are never modified."""
    
    if not BasePromptsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BasePromptsApi.subclasses[0]().update_prompt(promptId, update_prompt_request)

@router.get(
    "/v1/prompts/{promptId}/versions",
    responses={
        200: {
            "description": "Prompt versions",
            "model": PromptVersionListResponse,
        },
        400: {
            "description": "The request is invalid.",
            "model": ErrorDetails,
        },
        401: {
            "description": "Authentication is required or failed.",
            "model": ErrorDetails,
        },
        404: {
            "description": "The requested resource was not found.",
            "model": ErrorDetails,
        },
        422: {
            "description": "The request is syntactically valid but violates a domain rule.",
            "model": ErrorDetails,
        },
        500: {
            "description": "An unexpected server error occurred.",
            "model": ErrorDetails,
        },
    },
    response_model_by_alias=True,
    status_code=200,
    tags=["Prompts"],
    summary="List prompt versions",
)
async def list_prompt_versions(
    promptId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt.")]
 = Path(..., description="UUID of the prompt."),
    offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")] = Query(0, description="Number of records to skip.", alias="offset", ge=0),
    limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")] = Query(20, description="Maximum records to return.", alias="limit", ge=1, le=100),
    order: Annotated[Optional[SortOrder], Field(description="Direction applied to the selected sort field.")] = Query('DESC', description="Direction applied to the selected sort field.", alias="order"),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> PromptVersionListResponse:
    """Returns a paginated list of the versions of a prompt sorted by version number."""
    
    if not BasePromptsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BasePromptsApi.subclasses[0]().list_prompt_versions(promptId, offset, limit, order)

@router.post(
    "/v1/prompts/{promptId}/versions",
    responses={
        201: {
            "description": "Prompt version created",
            "model": PromptVersion,
        },
        400: {
            "description": "The request is invalid.",
            "model": ErrorDetails,
        },
        401: {
            "description": "Authentication is required or failed.",
            "model": ErrorDetails,
        },
        404: {
            "description": "The requested resource was not found.",
            "model": ErrorDetails,
        },
        422: {
            "description": "The request is syntactically valid but violates a domain rule.",
            "model": ErrorDetails,
        },
        500: {
            "description": "An unexpected server error occurred.",
            "model": ErrorDetails,
        },
    },
    response_model_by_alias=True,
    status_code=201,
    tags=["Prompts"],
    summary="Create a prompt version",
)
async def create_prompt_version(
    promptId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt.")]
 = Path(..., description="UUID of the prompt."),
    create_prompt_version_request: CreatePromptVersionRequest = Body(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> PromptVersion:
    """Appends an immutable version with the next version number to a prompt."""
    
    if not BasePromptsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BasePromptsApi.subclasses[0]().create_prompt_version(promptId, create_prompt_version_request)

@router.get(
    "/v1/prompts/{promptId}/versions/{version}",
    responses={
        200: {
            "description": "Prompt version",
            "model": PromptVersion,
        },
        401: {
            "description": "Authentication is required or failed.",
            "model": ErrorDetails,
        },
        404: {
            "description": "The requested resource was not found.",
            "model": ErrorDetails,
        },
        422: {
            "description": "The request is syntactically valid but violates a domain rule.",
            "model": ErrorDetails,
        },
        500: {
            "description": "An unexpected server error occurred.",
            "model": ErrorDetails,
        },
    },
    response_model_by_alias=True,
    status_code=200,
    tags=["Prompts"],
    summary="Get a prompt version",
)
async def get_prompt_version(
    promptId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt.")]
 = Path(..., description="UUID of the prompt."),
    version: Annotated[Annotated[int, Field(ge=1)], Field(description="Version number of the prompt.")] = Path(..., description="Version number of the prompt.", ge=1, examples=[2]),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> PromptVersion:
    """Returns the immutable content of one prompt version."""
    
    if not BasePromptsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BasePromptsApi.subclasses[0]().get_prompt_version(promptId, version)
