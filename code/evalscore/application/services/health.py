"""Health report values returned by the liveness and readiness probes."""

from dataclasses import dataclass
from enum import StrEnum


class HealthStatus(StrEnum):
    UP = "UP"
    DOWN = "DOWN"


@dataclass(frozen=True)
class HealthCheckResult:
    """Outcome of one dependency check, without connection details."""

    name: str
    status: HealthStatus


@dataclass(frozen=True)
class HealthReport:
    """Overall status, DOWN when any check is DOWN."""

    checks: tuple[HealthCheckResult, ...] = ()

    @property
    def status(self) -> HealthStatus:
        if any(check.status is HealthStatus.DOWN for check in self.checks):
            return HealthStatus.DOWN
        return HealthStatus.UP
