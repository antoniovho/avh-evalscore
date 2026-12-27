# coding: utf-8

from typing import Dict, List  # noqa: F401
import importlib
import pkgutil

from avh_evalscore_server.apis.reliability_api_base import BaseReliabilityApi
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
from typing import Any, Optional
from typing_extensions import Annotated
from uuid import UUID
from avh_evalscore_server.models.annotation import Annotation
from avh_evalscore_server.models.annotation_request import AnnotationRequest
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.evaluation_calibration import EvaluationCalibration
from avh_evalscore_server.models.run_calibration import RunCalibration
from avh_evalscore_server.models.run_reliability import RunReliability
from avh_evalscore_server.security_api import get_token_bearerAuth

router = APIRouter()

ns_pkg = avh_evalscore_server.impl
for _, name, _ in pkgutil.iter_modules(ns_pkg.__path__, ns_pkg.__name__ + "."):
    importlib.import_module(name)

@router.get(
    "/v1/evaluations/{evaluationId}/calibration",
    responses={
        200: {
            "description": "Evaluation calibration",
            "model": EvaluationCalibration,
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
    tags=["Reliability"],
    summary="Get evaluation judge calibration",
)
async def get_evaluation_calibration(
    evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
 = Path(..., description="UUID of the evaluation."),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> EvaluationCalibration:
    """Aggregate current human annotations from COMPLETED runs whose immutable scorecard equals the current evaluation scorecard. Excluded historical run IDs are returned explicitly. Unknown evaluation returns 404. No annotations produces empty statistics for every configured metric. Suggestions never change the scorecard."""
    
    if not BaseReliabilityApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseReliabilityApi.subclasses[0]().get_evaluation_calibration(evaluationId)

@router.get(
    "/v1/evaluation-runs/{runId}/reliability",
    responses={
        200: {
            "description": "Get run reliability",
            "model": RunReliability,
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
    tags=["Reliability"],
    summary="Get run reliability",
)
async def get_evaluation_run_reliability(
    runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
 = Path(..., description="UUID of the evaluation run."),
    k: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Number of attempts sampled without replacement per case.")] = Query(1, description="Number of attempts sampled without replacement per case.", alias="k", ge=1, le=100),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> RunReliability:
    """Requires COMPLETED (otherwise 409). Unknown run returns 404. Errors count as failures. No clamping of k; insufficient attempts return 422."""
    
    if not BaseReliabilityApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseReliabilityApi.subclasses[0]().get_evaluation_run_reliability(runId, k)

@router.get(
    "/v1/evaluation-runs/{runId}/calibration",
    responses={
        200: {
            "description": "Get judge calibration",
            "model": RunCalibration,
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
    tags=["Reliability"],
    summary="Get judge calibration",
)
async def get_evaluation_run_calibration(
    runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
 = Path(..., description="UUID of the evaluation run."),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> RunCalibration:
    """Requires COMPLETED (otherwise 409). Unknown run returns 404. Uses the immutable scorecard and judge verdicts. Threshold suggestions do not modify the evaluation."""
    
    if not BaseReliabilityApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseReliabilityApi.subclasses[0]().get_evaluation_run_calibration(runId)

@router.get(
    "/v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}",
    responses={
        200: {
            "description": "Get a human annotation",
            "model": Annotation,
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
    tags=["Reliability"],
    summary="Get a human annotation",
)
async def get_result_annotation(
    runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
 = Path(..., description="UUID of the evaluation run."),
    resultId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation result attempt.")]
 = Path(..., description="UUID of the evaluation result attempt."),
    metricId: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Metric identifier in the result.")]
 = Path(..., description="Metric identifier in the result.", min_length=1, max_length=100),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> Annotation:
    """Requires a COMPLETED run (otherwise 409). Unknown run, result or metric returns 404. Result must belong to run. Errored metrics may be annotated but are excluded from calibration. Missing annotation returns 404."""
    
    if not BaseReliabilityApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseReliabilityApi.subclasses[0]().get_result_annotation(runId, resultId, metricId)

@router.put(
    "/v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}",
    responses={
        200: {
            "description": "Replace a human annotation",
            "model": Annotation,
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
    tags=["Reliability"],
    summary="Replace a human annotation",
)
async def set_result_annotation(
    runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
 = Path(..., description="UUID of the evaluation run."),
    resultId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation result attempt.")]
 = Path(..., description="UUID of the evaluation result attempt."),
    metricId: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Metric identifier in the result.")]
 = Path(..., description="Metric identifier in the result.", min_length=1, max_length=100),
    annotation_request: AnnotationRequest = Body(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> Annotation:
    """Requires a COMPLETED run (otherwise 409). Unknown run, result or metric returns 404. Result must belong to run. Errored metrics may be annotated but are excluded from calibration. At least one non-null passed or score is required (422). One current annotation per result and metric; last write wins."""
    
    if not BaseReliabilityApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseReliabilityApi.subclasses[0]().set_result_annotation(runId, resultId, metricId, annotation_request)

@router.delete(
    "/v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}",
    responses={
        204: {
            "description": "Delete a human annotation",
            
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
    status_code=204,
    tags=["Reliability"],
    summary="Delete a human annotation",
)
async def delete_result_annotation(
    runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
 = Path(..., description="UUID of the evaluation run."),
    resultId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation result attempt.")]
 = Path(..., description="UUID of the evaluation result attempt."),
    metricId: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Metric identifier in the result.")]
 = Path(..., description="Metric identifier in the result.", min_length=1, max_length=100),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> None:
    """Requires a COMPLETED run (otherwise 409). Unknown run, result or metric returns 404. Result must belong to run. Errored metrics may be annotated but are excluded from calibration. Missing annotation returns 404."""
    
    if not BaseReliabilityApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseReliabilityApi.subclasses[0]().delete_result_annotation(runId, resultId, metricId)
