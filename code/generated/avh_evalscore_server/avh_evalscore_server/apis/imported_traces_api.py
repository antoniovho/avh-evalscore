# coding: utf-8

from typing import Dict, List  # noqa: F401
import importlib
import pkgutil

from avh_evalscore_server.apis.imported_traces_api_base import BaseImportedTracesApi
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
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.evaluation_run import EvaluationRun
from avh_evalscore_server.models.import_traces_request import ImportTracesRequest
from avh_evalscore_server.models.import_traces_response import ImportTracesResponse
from avh_evalscore_server.models.imported_trace import ImportedTrace
from avh_evalscore_server.models.imported_trace_list_response import ImportedTraceListResponse
from avh_evalscore_server.models.schedule_trace_run_request import ScheduleTraceRunRequest
from avh_evalscore_server.security_api import get_token_bearerAuth, get_token_ingestionKey

router = APIRouter()

ns_pkg = avh_evalscore_server.impl
for _, name, _ in pkgutil.iter_modules(ns_pkg.__path__, ns_pkg.__name__ + "."):
    importlib.import_module(name)

@router.get(
    "/v1/traces",
    responses={
        200: {
            "description": "Operation completed or accepted.",
            "model": ImportedTraceListResponse,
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
    tags=["Imported Traces"],
    summary="List imported traces",
)
async def list_imported_traces(
    offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")] = Query(0, description="Number of records to skip.", alias="offset", ge=0),
    limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")] = Query(20, description="Maximum records to return.", alias="limit", ge=1, le=100),
    trace_id: Annotated[Optional[Annotated[str, Field(strict=True, max_length=255)]], Field(description="")]
 = Query(None, description="", alias="traceId", max_length=255),
    session_id: Annotated[Optional[Annotated[str, Field(strict=True, max_length=255)]], Field(description="")]
 = Query(None, description="", alias="sessionId", max_length=255),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> ImportedTraceListResponse:
    """Lists imported snapshots ordered by creation time and UUID descending."""
    
    if not BaseImportedTracesApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseImportedTracesApi.subclasses[0]().list_imported_traces(offset, limit, trace_id, session_id)

@router.post(
    "/v1/traces",
    responses={
        200: {
            "description": "Operation completed or accepted.",
            "model": ImportTracesResponse,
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
    tags=["Imported Traces"],
    summary="Import traces",
)
async def import_traces(
    import_traces_request: ImportTracesRequest = Body(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
    token_ingestionKey: TokenModel = Security(
        get_token_ingestionKey
    ),
) -> ImportTracesResponse:
    """Atomically imports a normalized trace or a LiteLLM generic_api batch. Events are grouped within the request by trace_id, falling back to session_id and then id. Groups are immutable; later batches create separate snapshots retrievable by traceId/sessionId. Identical normalized evidence is deduplicated. Different content creates a new snapshot. Accepts chat completion events only, with a maximum body size of 5 MiB. Never invokes a provider. Unknown provider metadata and credentials are discarded."""
    
    if not BaseImportedTracesApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseImportedTracesApi.subclasses[0]().import_traces(import_traces_request)

@router.get(
    "/v1/traces/{traceId}",
    responses={
        200: {
            "description": "Operation completed or accepted.",
            "model": ImportedTrace,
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
    tags=["Imported Traces"],
    summary="Get imported trace",
)
async def get_imported_trace(
    traceId: Annotated[Annotated[UUID, Field()], Field(description="")]
 = Path(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> ImportedTrace:
    """Returns complete imported evidence."""
    
    if not BaseImportedTracesApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseImportedTracesApi.subclasses[0]().get_imported_trace(traceId)

@router.post(
    "/v1/evaluations/{evaluationId}/trace-runs",
    responses={
        202: {
            "description": "Run scheduled.",
            "model": EvaluationRun,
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
    tags=["Imported Traces"],
    summary="Schedule trace run",
)
async def schedule_trace_run(
    evaluationId: Annotated[Annotated[UUID, Field()], Field(description="")]
 = Path(..., description=""),
    schedule_trace_run_request: ScheduleTraceRunRequest = Body(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> EvaluationRun:
    """Pins selected cases and imported evidence with the current scorecard. Each case must belong to this evaluation and appear once. Runs exactly one attempt per binding regardless of evaluation repetitions. Uses existing run lifecycle, results and cancellation. Never checks or invokes the target or resolves its prompt; judge access remains necessary for judge-based metrics. Failed external executions and empty final textual responses produce ERROR results with evidence retained. Returns 404 for missing cases or traces and 422 for invalid bindings."""
    
    if not BaseImportedTracesApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseImportedTracesApi.subclasses[0]().schedule_trace_run(evaluationId, schedule_trace_run_request)
