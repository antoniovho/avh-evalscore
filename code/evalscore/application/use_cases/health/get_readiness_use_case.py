from evalscore.application.ports.input.health.get_readiness_port import GetReadinessPort
from evalscore.application.ports.output.health.database_health_port import DatabaseHealthPort
from evalscore.application.services.health import HealthCheckResult, HealthReport, HealthStatus


class GetReadinessUseCase(GetReadinessPort):
    """Report whether the service dependencies can serve requests."""

    def __init__(self, database: DatabaseHealthPort) -> None:
        self._database = database

    async def execute(self) -> HealthReport:
        """Check the database."""
        status = HealthStatus.UP if await self._database.is_up() else HealthStatus.DOWN
        return HealthReport(checks=(HealthCheckResult(name="database", status=status),))
