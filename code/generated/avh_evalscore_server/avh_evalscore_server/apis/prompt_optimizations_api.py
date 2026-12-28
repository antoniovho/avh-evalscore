# coding: utf-8

from typing import Dict, List  # noqa: F401
import importlib
import pkgutil

from avh_evalscore_server.apis.prompt_optimizations_api_base import BasePromptOptimizationsApi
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
from avh_evalscore_server.models.create_optimization_experiment_request import CreateOptimizationExperimentRequest
from avh_evalscore_server.models.create_prompt_optimization_request import CreatePromptOptimizationRequest
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.experiment import Experiment
from avh_evalscore_server.models.prompt_optimization import PromptOptimization
from avh_evalscore_server.models.prompt_optimization_list_response import PromptOptimizationListResponse
from avh_evalscore_server.models.sort_order import SortOrder
from avh_evalscore_server.security_api import get_token_bearerAuth

router = APIRouter()

ns_pkg = avh_evalscore_server.impl
for _, name, _ in pkgutil.iter_modules(ns_pkg.__path__, ns_pkg.__name__ + "."):
    importlib.import_module(name)

@router.get(
    "/v1/prompt-optimizations",
    responses={
        200: {
            "description": "List prompt optimizations",
            "model": PromptOptimizationListResponse,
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
    tags=["Prompt Optimizations"],
    summary="List prompt optimizations",
)
async def list_prompt_optimizations(
    offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")] = Query(0, description="Number of records to skip.", alias="offset", ge=0),
    limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")] = Query(20, description="Maximum records to return.", alias="limit", ge=1, le=100),
    order: Annotated[Optional[SortOrder], Field(description="Direction applied to the selected sort field.")] = Query('DESC', description="Direction applied to the selected sort field.", alias="order"),
    evaluation_id: Annotated[Optional[Annotated[UUID, Field()]], Field(description="Filter by evaluation UUID.")]
 = Query(None, description="Filter by evaluation UUID.", alias="evaluationId"),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> PromptOptimizationListResponse:
    """Returns jobs ordered by creation time and UUID, with offset pagination."""
    
    if not BasePromptOptimizationsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BasePromptOptimizationsApi.subclasses[0]().list_prompt_optimizations(offset, limit, order, evaluation_id)

@router.post(
    "/v1/prompt-optimizations",
    responses={
        202: {
            "description": "Queue prompt optimization",
            "model": PromptOptimization,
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
    status_code=202,
    tags=["Prompt Optimizations"],
    summary="Queue prompt optimization",
)
async def create_prompt_optimization(
    create_prompt_optimization_request: CreatePromptOptimizationRequest = Body(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> PromptOptimization:
    """Queues GEPA using immutable snapshots from a COMPLETED run with a LOCAL prompt and a scorecard judge. At least two distinct cases must have a failed selected metric without metric errors. ERROR-only cases are excluded. Selected metric IDs must exist in the source scorecard. No provider calls occur during the HTTP request. The job has a 30-minute deadline. Candidates preserve template variables and are atomically stored as versions of a new LOCAL prompt with OPTIMIZER origin; existing prompts and evaluations are unchanged. GEPA may retain the base prompt, reported by changedFromBase&#x3D;false. A failed job publishes no candidates. Credentials and provider error bodies are never exposed. Returns 422 for incompatible source evidence."""
    
    if not BasePromptOptimizationsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BasePromptOptimizationsApi.subclasses[0]().create_prompt_optimization(create_prompt_optimization_request)

@router.get(
    "/v1/prompt-optimizations/{optimizationId}",
    responses={
        200: {
            "description": "Get prompt optimization",
            "model": PromptOptimization,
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
    tags=["Prompt Optimizations"],
    summary="Get prompt optimization",
)
async def get_prompt_optimization(
    optimizationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt optimization.")]
 = Path(..., description="UUID of the prompt optimization."),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> PromptOptimization:
    """Get prompt optimization"""
    
    if not BasePromptOptimizationsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BasePromptOptimizationsApi.subclasses[0]().get_prompt_optimization(optimizationId)

@router.post(
    "/v1/prompt-optimizations/{optimizationId}/experiments",
    responses={
        202: {
            "description": "Compare base prompt and candidates",
            "model": Experiment,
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
    status_code=202,
    tags=["Prompt Optimizations"],
    summary="Compare base prompt and candidates",
)
async def create_optimization_experiment(
    optimizationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt optimization.")]
 = Path(..., description="UUID of the prompt optimization."),
    create_optimization_experiment_request: CreateOptimizationExperimentRequest = Body(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> Experiment:
    """Schedules a new experiment from a COMPLETED optimization, using the original full case and evaluation snapshots. The baseline uses the original pinned prompt; each candidate uses an OPTIMIZER version. Current evaluation edits do not affect the experiment. Repeated requests create separate experiments. Returns 422 unless the job completed with candidates."""
    
    if not BasePromptOptimizationsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BasePromptOptimizationsApi.subclasses[0]().create_optimization_experiment(optimizationId, create_optimization_experiment_request)
