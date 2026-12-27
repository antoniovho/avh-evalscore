# coding: utf-8

from typing import Dict, List  # noqa: F401
import importlib
import pkgutil

from avh_evalscore_server.apis.catalog_api_base import BaseCatalogApi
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
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.judge_profile_catalog import JudgeProfileCatalog
from avh_evalscore_server.models.metric_catalog import MetricCatalog
from avh_evalscore_server.models.profile_models import ProfileModels
from avh_evalscore_server.models.profile_prompts import ProfilePrompts
from avh_evalscore_server.models.remote_prompt import RemotePrompt
from avh_evalscore_server.models.target_kind import TargetKind
from avh_evalscore_server.models.target_profile_catalog import TargetProfileCatalog
from avh_evalscore_server.security_api import get_token_bearerAuth

router = APIRouter()

ns_pkg = avh_evalscore_server.impl
for _, name, _ in pkgutil.iter_modules(ns_pkg.__path__, ns_pkg.__name__ + "."):
    importlib.import_module(name)

@router.get(
    "/v1/catalog/metrics",
    responses={
        200: {
            "description": "List supported metrics",
            "model": MetricCatalog,
        },
        401: {
            "description": "Authentication is required or failed.",
            "model": ErrorDetails,
        },
        500: {
            "description": "An unexpected server error occurred.",
            "model": ErrorDetails,
        },
    },
    response_model_by_alias=True,
    status_code=200,
    tags=["Catalog"],
    summary="List supported metrics",
)
async def list_catalog_metrics(
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> MetricCatalog:
    """Returns each supported metric with its family, case kinds, required case fields, configuration parameters and judge requirements."""
    
    if not BaseCatalogApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseCatalogApi.subclasses[0]().list_catalog_metrics()

@router.get(
    "/v1/catalog/judge-profiles",
    responses={
        200: {
            "description": "List judge profiles",
            "model": JudgeProfileCatalog,
        },
        401: {
            "description": "Authentication is required or failed.",
            "model": ErrorDetails,
        },
        500: {
            "description": "An unexpected server error occurred.",
            "model": ErrorDetails,
        },
    },
    response_model_by_alias=True,
    status_code=200,
    tags=["Catalog"],
    summary="List judge profiles",
)
async def list_judge_profiles(
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> JudgeProfileCatalog:
    """Returns the judge profiles configured in the service environment and their provider. It does not contact any provider."""
    
    if not BaseCatalogApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseCatalogApi.subclasses[0]().list_judge_profiles()

@router.get(
    "/v1/catalog/judge-profiles/{profileName}/models",
    responses={
        200: {
            "description": "List judge profile models",
            "model": ProfileModels,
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
    tags=["Catalog"],
    summary="List judge profile models",
)
async def list_judge_profile_models(
    profileName: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Name of a provider profile configured in the service environment.")]
 = Path(..., description="Name of a provider profile configured in the service environment.", min_length=1, max_length=100),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> ProfileModels:
    """Reads the model catalogue visible to one judge profile live from its provider. An unreachable provider returns status UNAVAILABLE with a safe detail instead of an error."""
    
    if not BaseCatalogApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseCatalogApi.subclasses[0]().list_judge_profile_models(profileName)

@router.get(
    "/v1/catalog/target-profiles",
    responses={
        200: {
            "description": "List target profiles",
            "model": TargetProfileCatalog,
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
    tags=["Catalog"],
    summary="List target profiles",
)
async def list_target_profiles(
    kind: Annotated[Optional[TargetKind], Field(description="Return only target profiles of this kind.")] = Query(None, description="Return only target profiles of this kind.", alias="kind"),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> TargetProfileCatalog:
    """Returns the target profiles configured in the service environment and whether they require a model. It does not contact any provider."""
    
    if not BaseCatalogApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseCatalogApi.subclasses[0]().list_target_profiles(kind)

@router.get(
    "/v1/catalog/target-profiles/{targetKind}/{profileName}/models",
    responses={
        200: {
            "description": "List target profile models",
            "model": ProfileModels,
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
    tags=["Catalog"],
    summary="List target profile models",
)
async def list_target_profile_models(
    targetKind: Annotated[TargetKind, Field(description="Kind of target profile.")] = Path(..., description="Kind of target profile."),
    profileName: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Name of a provider profile configured in the service environment.")]
 = Path(..., description="Name of a provider profile configured in the service environment.", min_length=1, max_length=100),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> ProfileModels:
    """Reads the model catalogue visible to one target profile live from its provider. HTTP target profiles return status UNKNOWN because their generic contract cannot expose a catalogue."""
    
    if not BaseCatalogApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseCatalogApi.subclasses[0]().list_target_profile_models(targetKind, profileName)

@router.get(
    "/v1/catalog/target-profiles/{targetKind}/{profileName}/prompts",
    responses={
        200: {
            "description": "Target profile prompts",
            "model": ProfilePrompts,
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
    tags=["Catalog"],
    summary="List target profile prompts",
)
async def list_target_profile_prompts(
    targetKind: Annotated[TargetKind, Field(description="Kind of target profile.")] = Path(..., description="Kind of target profile."),
    profileName: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Name of a provider profile configured in the service environment.")]
 = Path(..., description="Name of a provider profile configured in the service environment.", min_length=1, max_length=100),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> ProfilePrompts:
    """Reads the prompts visible to one target profile live from its provider registry. Only LITELLM profiles with a gateway expose prompts; other profiles return status UNKNOWN."""
    
    if not BaseCatalogApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseCatalogApi.subclasses[0]().list_target_profile_prompts(targetKind, profileName)

@router.get(
    "/v1/catalog/target-profiles/{targetKind}/{profileName}/prompts/{promptId}",
    responses={
        200: {
            "description": "Target profile prompt",
            "model": RemotePrompt,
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
        502: {
            "description": "An upstream dependency returned an invalid response.",
            "model": ErrorDetails,
        },
    },
    response_model_by_alias=True,
    status_code=200,
    tags=["Catalog"],
    summary="Get a target profile prompt",
)
async def get_target_profile_prompt(
    targetKind: Annotated[TargetKind, Field(description="Kind of target profile.")] = Path(..., description="Kind of target profile."),
    profileName: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Name of a provider profile configured in the service environment.")]
 = Path(..., description="Name of a provider profile configured in the service environment.", min_length=1, max_length=100),
    promptId: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=255)], Field(description="Identifier of a prompt in the provider of the target profile. A version suffix such as &#x60;.v2&#x60; selects that version. It must start with a letter or digit followed by letters, digits, &#x60;_&#x60;, &#x60;.&#x60;, &#x60;:&#x60; or &#x60;-&#x60;; other values are rejected with 422.")]
 = Path(..., description="Identifier of a prompt in the provider of the target profile. A version suffix such as &#x60;.v2&#x60; selects that version. It must start with a letter or digit followed by letters, digits, &#x60;_&#x60;, &#x60;.&#x60;, &#x60;:&#x60; or &#x60;-&#x60;; other values are rejected with 422.", min_length=1, max_length=255, examples=["support-agent"]),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> RemotePrompt:
    """Reads one prompt live from the registry of a LITELLM target profile. Returns 404 when the profile or the prompt does not exist, 422 when the profile cannot expose prompts and 502 when the provider fails."""
    
    if not BaseCatalogApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseCatalogApi.subclasses[0]().get_target_profile_prompt(targetKind, profileName, promptId)
