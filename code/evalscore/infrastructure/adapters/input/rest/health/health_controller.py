"""Controller implementing the generated, unauthenticated health API."""

from http import HTTPStatus

from avh_evalscore_server.apis.health_api_base import BaseHealthApi
from avh_evalscore_server.models.health import Health
from fastapi.responses import JSONResponse

from evalscore.application.ports.input.health.get_readiness_port import GetReadinessPort
from evalscore.application.services.health import HealthReport, HealthStatus
from evalscore.bootstrap.container import get_injector


class HealthController(BaseHealthApi):
    """Serve liveness without dependencies and readiness from its use case."""

    async def get_liveness(self):
        return _to_health(HealthReport())

    async def get_readiness(self):
        report = await get_injector().inject(GetReadinessPort).execute()
        health = _to_health(report)
        if report.status is HealthStatus.DOWN:
            # The contract documents the same Health body for 503 responses.
            return JSONResponse(
                status_code=HTTPStatus.SERVICE_UNAVAILABLE,
                content=health.to_dict(),
            )
        return health


def _to_health(report: HealthReport) -> Health:
    return Health.from_dict(
        {
            "status": report.status.value,
            "checks": [
                {"name": check.name, "status": check.status.value} for check in report.checks
            ],
        }
    )
