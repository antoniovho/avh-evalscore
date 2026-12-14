# coding: utf-8

from typing import Dict, List  # noqa: F401
import importlib
import pkgutil

from avh_evalscore_server.apis.health_api_base import BaseHealthApi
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
from avh_evalscore_server.models.health import Health


router = APIRouter()

ns_pkg = avh_evalscore_server.impl
for _, name, _ in pkgutil.iter_modules(ns_pkg.__path__, ns_pkg.__name__ + "."):
    importlib.import_module(name)

@router.get(
    "/health/live",
    responses={
        200: {"model": Health, "description": "The process is running"},
    },
    status_code=200,
    tags=["Health"],
    summary="Liveness probe",
    response_model_by_alias=True,
)
async def get_liveness(
) -> Health:
    """Reports that the process is running. It does not check dependencies."""
    if not BaseHealthApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseHealthApi.subclasses[0]().get_liveness()

@router.get(
    "/health/ready",
    responses={
        200: {"model": Health, "description": "The service is ready"},
        503: {"model": Health, "description": "A dependency is down"},
    },
    status_code=200,
    tags=["Health"],
    summary="Readiness probe",
    response_model_by_alias=True,
)
async def get_readiness(
) -> Health:
    """Reports whether the service can serve requests. It checks the database and returns 503 when a dependency is down. Check details never include connection data or secrets."""
    if not BaseHealthApi.subclasses:
        raise HTTPException(status_code=500, detail="Not implemented")
    return await BaseHealthApi.subclasses[0]().get_readiness()
