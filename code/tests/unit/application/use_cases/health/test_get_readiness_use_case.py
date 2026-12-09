import pytest

from evalscore.application.services.health import HealthCheckResult, HealthStatus
from evalscore.application.use_cases.health.get_readiness_use_case import GetReadinessUseCase


class TestGetReadinessUseCase:
    @pytest.mark.parametrize(
        ("database_up", "status"),
        [(True, HealthStatus.UP), (False, HealthStatus.DOWN)],
        ids=["database-up", "database-down"],
    )
    async def test_when_database_is_checked_expect_report_status(
        self, mocker, database_up: bool, status: HealthStatus
    ) -> None:
        database = mocker.Mock(is_up=mocker.AsyncMock(return_value=database_up))

        report = await GetReadinessUseCase(database).execute()

        assert report.checks == (HealthCheckResult("database", status),)
        assert report.status is status
