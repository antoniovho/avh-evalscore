import json

import pytest

from evalscore.application.services.health import HealthCheckResult, HealthReport, HealthStatus
from evalscore.infrastructure.adapters.input.rest.health import health_controller


class TestHealthController:
    async def test_when_liveness_is_requested_expect_up_without_dependencies(self) -> None:
        response = await health_controller.HealthController().get_liveness()

        assert response.to_dict() == {"status": "UP", "checks": []}

    @pytest.mark.parametrize(
        ("status", "expected_code"),
        [(HealthStatus.UP, None), (HealthStatus.DOWN, 503)],
        ids=["ready", "not-ready"],
    )
    async def test_when_readiness_is_requested_expect_503_only_when_down(
        self, monkeypatch, mocker, status: HealthStatus, expected_code: int | None
    ) -> None:
        report = HealthReport(checks=(HealthCheckResult("database", status),))
        injector = mocker.Mock(
            inject=lambda _port: mocker.Mock(execute=mocker.AsyncMock(return_value=report))
        )
        monkeypatch.setattr(health_controller, "get_injector", lambda: injector)

        response = await health_controller.HealthController().get_readiness()

        expected = {
            "status": status.value,
            "checks": [{"name": "database", "status": status.value}],
        }
        if expected_code is None:
            assert response.to_dict() == expected
        else:
            assert response.status_code == expected_code
            assert json.loads(response.body) == expected
