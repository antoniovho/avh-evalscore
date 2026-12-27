# coding: utf-8

from typing import Dict, List  # noqa: F401
import importlib
import pkgutil

from avh_evalscore_server.apis.comparisons_api_base import BaseComparisonsApi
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
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.evaluation_baseline import EvaluationBaseline
from avh_evalscore_server.models.gate_policy import GatePolicy
from avh_evalscore_server.models.gate_policy_request import GatePolicyRequest
from avh_evalscore_server.models.gate_verdict import GateVerdict
from avh_evalscore_server.models.run_comparison import RunComparison
from avh_evalscore_server.models.set_evaluation_baseline_request import SetEvaluationBaselineRequest
from avh_evalscore_server.security_api import get_token_bearerAuth

router = APIRouter()

ns_pkg = avh_evalscore_server.impl
for _, name, _ in pkgutil.iter_modules(ns_pkg.__path__, ns_pkg.__name__ + "."):
    importlib.import_module(name)

@router.get(
    "/v1/evaluations/{evaluationId}/baseline",
    responses={
        200: {
            "description": "Evaluation baseline",
            "model": EvaluationBaseline,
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
    tags=["Comparisons"],
    summary="Get the evaluation baseline",
)
async def get_evaluation_baseline(
    evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
 = Path(..., description="UUID of the evaluation."),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> EvaluationBaseline:
    """Returns the reference run of an evaluation; 404 when none is set."""
    
    if not BaseComparisonsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseComparisonsApi.subclasses[0]().get_evaluation_baseline(evaluationId)

@router.put(
    "/v1/evaluations/{evaluationId}/baseline",
    responses={
        200: {
            "description": "Evaluation baseline set",
            "model": EvaluationBaseline,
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
    tags=["Comparisons"],
    summary="Set the evaluation baseline",
)
async def set_evaluation_baseline(
    evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
 = Path(..., description="UUID of the evaluation."),
    set_evaluation_baseline_request: SetEvaluationBaselineRequest = Body(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> EvaluationBaseline:
    """Sets a run of the evaluation as its baseline. Returns 404 when the run does not exist, 409 when it is not COMPLETED and 422 when it belongs to another evaluation."""
    
    if not BaseComparisonsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseComparisonsApi.subclasses[0]().set_evaluation_baseline(evaluationId, set_evaluation_baseline_request)

@router.delete(
    "/v1/evaluations/{evaluationId}/baseline",
    responses={
        204: {
            "description": "Evaluation baseline cleared",
            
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
    status_code=204,
    tags=["Comparisons"],
    summary="Clear the evaluation baseline",
)
async def delete_evaluation_baseline(
    evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
 = Path(..., description="UUID of the evaluation."),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> None:
    """Removes the baseline of an evaluation; 404 when none is set."""
    
    if not BaseComparisonsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseComparisonsApi.subclasses[0]().delete_evaluation_baseline(evaluationId)

@router.get(
    "/v1/evaluations/{evaluationId}/gate-policy",
    responses={
        200: {
            "description": "Gate policy",
            "model": GatePolicy,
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
    tags=["Comparisons"],
    summary="Get the evaluation gate policy",
)
async def get_evaluation_gate_policy(
    evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
 = Path(..., description="UUID of the evaluation."),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> GatePolicy:
    """Returns the quality gate of an evaluation; 404 when none is set."""
    
    if not BaseComparisonsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseComparisonsApi.subclasses[0]().get_evaluation_gate_policy(evaluationId)

@router.put(
    "/v1/evaluations/{evaluationId}/gate-policy",
    responses={
        200: {
            "description": "Gate policy set",
            "model": GatePolicy,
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
    tags=["Comparisons"],
    summary="Set the evaluation gate policy",
)
async def set_evaluation_gate_policy(
    evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
 = Path(..., description="UUID of the evaluation."),
    gate_policy_request: GatePolicyRequest = Body(..., description=""),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> GatePolicy:
    """Creates or replaces the quality gate of an evaluation. Returns 422 when no rule is set or a required metric is not in the current scorecard."""
    
    if not BaseComparisonsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseComparisonsApi.subclasses[0]().set_evaluation_gate_policy(evaluationId, gate_policy_request)

@router.delete(
    "/v1/evaluations/{evaluationId}/gate-policy",
    responses={
        204: {
            "description": "Gate policy deleted",
            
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
    status_code=204,
    tags=["Comparisons"],
    summary="Delete the evaluation gate policy",
)
async def delete_evaluation_gate_policy(
    evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
 = Path(..., description="UUID of the evaluation."),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> None:
    """Removes the quality gate of an evaluation; 404 when none is set."""
    
    if not BaseComparisonsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseComparisonsApi.subclasses[0]().delete_evaluation_gate_policy(evaluationId)

@router.get(
    "/v1/evaluation-runs/{runId}/comparison",
    responses={
        200: {
            "description": "Run comparison",
            "model": RunComparison,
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
    tags=["Comparisons"],
    summary="Compare a run with a baseline",
)
async def compare_evaluation_run(
    runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
 = Path(..., description="UUID of the evaluation run."),
    baseline_run_id: Annotated[Optional[Annotated[UUID, Field()]], Field(description="Run used as the reference. When omitted, the baseline run of the evaluation is used; 422 is returned if the evaluation has no baseline.")]
 = Query(None, description="Run used as the reference. When omitted, the baseline run of the evaluation is used; 422 is returned if the evaluation has no baseline.", alias="baselineRunId"),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> RunComparison:
    """Compares a run with another run of the same evaluation, by default its baseline. Returns 409 when either run is not COMPLETED and 422 when there is no baseline or the baseline belongs to another evaluation."""
    
    if not BaseComparisonsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseComparisonsApi.subclasses[0]().compare_evaluation_run(runId, baseline_run_id)

@router.get(
    "/v1/evaluation-runs/{runId}/gate",
    responses={
        200: {
            "description": "Gate verdict",
            "model": GateVerdict,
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
    tags=["Comparisons"],
    summary="Evaluate the gate for a run",
)
async def get_evaluation_run_gate(
    runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
 = Path(..., description="UUID of the evaluation run."),
    token_bearerAuth: TokenModel = Security(
        get_token_bearerAuth
    ),
) -> GateVerdict:
    """Checks a run against the gate policy of its evaluation, using the evaluation baseline for relative rules. Returns 404 when the evaluation has no gate policy and 409 when the run is not COMPLETED. Relative rules are SKIPPED without a usable baseline."""
    
    if not BaseComparisonsApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseComparisonsApi.subclasses[0]().get_evaluation_run_gate(runId)
