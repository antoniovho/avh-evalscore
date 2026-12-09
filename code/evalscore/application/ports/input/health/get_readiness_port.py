from typing import Protocol

from evalscore.application.services.health import HealthReport


class GetReadinessPort(Protocol):
    """Inbound port for the readiness probe."""

    async def execute(self) -> HealthReport:
        """Return the status of every dependency."""
        ...
