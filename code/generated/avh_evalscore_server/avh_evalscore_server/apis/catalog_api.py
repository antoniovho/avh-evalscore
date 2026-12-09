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
    Response,
    Security,
    status,
)
from avh_evalscore_server.models.extra_models import TokenModel  # noqa: F401
from pydantic import Field
from typing import Optional
from typing_extensions import Annotated
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.judge_profile_catalog import JudgeProfileCatalog
from avh_evalscore_server.models.metric_catalog import MetricCatalog
from avh_evalscore_server.models.profile_models import ProfileModels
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
        200: {"model": MetricCatalog, "description": "List supported metrics"},
        401: {"model": ErrorDetails, "description": "Authentication is required or failed."},
        500: {"model": ErrorDetails, "description": "An unexpected server error occurred."},
    },
    status_code=200,
    tags=["Catalog"],
    summary="List supported metrics",
    response_model_by_alias=True,
)
async def list_catalog_metrics(
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> MetricCatalog:
    """Returns every metric an evaluator can apply, with its family, description and authoring requirements."""
    if not BaseCatalogApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseCatalogApi.subclasses[0]().list_catalog_metrics()

@router.get(
    "/v1/catalog/judge-profiles",
    responses={
        200: {"model": JudgeProfileCatalog, "description": "List judge profiles"},
        401: {"model": ErrorDetails, "description": "Authentication is required or failed."},
        500: {"model": ErrorDetails, "description": "An unexpected server error occurred."},
    },
    status_code=200,
    tags=["Catalog"],
    summary="List judge profiles",
    response_model_by_alias=True,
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
        200: {"model": ProfileModels, "description": "List judge profile models"},
        401: {"model": ErrorDetails, "description": "Authentication is required or failed."},
        404: {"model": ErrorDetails, "description": "The requested resource was not found."},
        422: {"model": ErrorDetails, "description": "The request is syntactically valid but violates a domain rule."},
        500: {"model": ErrorDetails, "description": "An unexpected server error occurred."},
    },
    status_code=200,
    tags=["Catalog"],
    summary="List judge profile models",
    response_model_by_alias=True,
)
async def list_judge_profile_models(
    profileName: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Name of a provider profile configured in the service environment.")] = Path(..., description="Name of a provider profile configured in the service environment.", min_length=1, max_length=100),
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
        200: {"model": TargetProfileCatalog, "description": "List target profiles"},
        401: {"model": ErrorDetails, "description": "Authentication is required or failed."},
        422: {"model": ErrorDetails, "description": "The request is syntactically valid but violates a domain rule."},
        500: {"model": ErrorDetails, "description": "An unexpected server error occurred."},
    },
    status_code=200,
    tags=["Catalog"],
    summary="List target profiles",
    response_model_by_alias=True,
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
        200: {"model": ProfileModels, "description": "List target profile models"},
        401: {"model": ErrorDetails, "description": "Authentication is required or failed."},
        404: {"model": ErrorDetails, "description": "The requested resource was not found."},
        422: {"model": ErrorDetails, "description": "The request is syntactically valid but violates a domain rule."},
        500: {"model": ErrorDetails, "description": "An unexpected server error occurred."},
    },
    status_code=200,
    tags=["Catalog"],
    summary="List target profile models",
    response_model_by_alias=True,
)
async def list_target_profile_models(
    targetKind: Annotated[TargetKind, Field(description="Kind of target profile.")] = Path(..., description="Kind of target profile."),
    profileName: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Name of a provider profile configured in the service environment.")] = Path(..., description="Name of a provider profile configured in the service environment.", min_length=1, max_length=100),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> ProfileModels:
    """Reads the model catalogue visible to one target profile live from its provider. HTTP target profiles return status UNKNOWN because their generic contract cannot expose a catalogue."""
    if not BaseCatalogApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseCatalogApi.subclasses[0]().list_target_profile_models(targetKind, profileName)
