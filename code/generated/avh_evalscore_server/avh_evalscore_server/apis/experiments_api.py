# coding: utf-8

from typing import Dict, List  # noqa: F401
import importlib
import pkgutil

from avh_evalscore_server.apis.experiments_api_base import BaseExperimentsApi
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
from avh_evalscore_server.models.create_experiment_request import CreateExperimentRequest
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.experiment import Experiment
from avh_evalscore_server.models.experiment_list_response import ExperimentListResponse
from avh_evalscore_server.models.experiment_sort_by import ExperimentSortBy
from avh_evalscore_server.models.leaderboard import Leaderboard
from avh_evalscore_server.models.sort_order import SortOrder
from avh_evalscore_server.security_api import get_token_bearerAuth

router = APIRouter()

ns_pkg = avh_evalscore_server.impl
for _, name, _ in pkgutil.iter_modules(ns_pkg.__path__, ns_pkg.__name__ + "."):
    importlib.import_module(name)

@router.get(
    "/v1/experiments",
    responses={
        200: {
            "description": "Experiments",
            "model": ExperimentListResponse,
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
    tags=["Experiments"],
    summary="List experiments",
)
async def list_experiments(
    offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")] = Query(0, description="Number of records to skip.", alias="offset", ge=0),
    limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")] = Query(20, description="Maximum records to return.", alias="limit", ge=1, le=100),
    order: Annotated[Optional[SortOrder], Field(description="Direction applied to the selected sort field.")] = Query('DESC', description="Direction applied to the selected sort field.", alias="order"),
    sort_by: Annotated[Optional[ExperimentSortBy], Field(description="Field used to sort experiments.")] = Query('CREATED_AT', description="Field used to sort experiments.", alias="sortBy"),
    evaluation_id: Annotated[Optional[Annotated[UUID, Field()]], Field(description="Return only experiments of this evaluation.")]
 = Query(None, description="Return only experiments of this evaluation.", alias="evaluationId"),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> ExperimentListResponse:
    """Returns a paginated list of experiments, optionally filtered by evaluation."""
    
    if not BaseExperimentsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseExperimentsApi.subclasses[0]().list_experiments(offset, limit, order, sort_by, evaluation_id)

@router.post(
    "/v1/experiments",
    responses={
        202: {
            "description": "Experiment accepted",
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
        502: {
            "description": "An upstream dependency returned an invalid response.",
            "model": ErrorDetails,
        },
    },
    response_model_by_alias=True,
    status_code=202,
    tags=["Experiments"],
    summary="Create an experiment",
)
async def create_experiment(
    create_experiment_request: CreateExperimentRequest = Body(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> Experiment:
    """Captures the evaluation cases and scorecard and schedules one run per variant. Returns 422 for duplicate variant names, an unknown baseline variant, an arena without a scorecard judge or an unusable prompt, and 502 when a referenced remote prompt cannot be read."""
    
    if not BaseExperimentsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseExperimentsApi.subclasses[0]().create_experiment(create_experiment_request)

@router.get(
    "/v1/experiments/{experimentId}",
    responses={
        200: {
            "description": "Experiment",
            "model": Experiment,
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
    tags=["Experiments"],
    summary="Get an experiment",
)
async def get_experiment(
    experimentId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the experiment.")]
 = Path(..., description="UUID of the experiment."),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> Experiment:
    """Returns an experiment with the current status of its variant runs and arena."""
    
    if not BaseExperimentsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseExperimentsApi.subclasses[0]().get_experiment(experimentId)

@router.get(
    "/v1/experiments/{experimentId}/leaderboard",
    responses={
        200: {
            "description": "Leaderboard",
            "model": Leaderboard,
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
    tags=["Experiments"],
    summary="Get the experiment leaderboard",
)
async def get_experiment_leaderboard(
    experimentId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the experiment.")]
 = Path(..., description="UUID of the experiment."),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> Leaderboard:
    """Ranks the variants with bootstrap confidence intervals, pass@k, cost, latency, Elo, Pareto front, paired significance against the baseline and tool confusion. Returns 409 while the experiment is RUNNING."""
    
    if not BaseExperimentsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseExperimentsApi.subclasses[0]().get_experiment_leaderboard(experimentId)
