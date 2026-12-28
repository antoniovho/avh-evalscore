import asyncio

import httpx
import pytest
from opyoid import Injector
from pytest_mock import MockerFixture

from evalscore import main
from evalscore.application.ports.input.evaluation_runs.process_next_evaluation_run_port import (
    ProcessNextEvaluationRunPort,
)
from evalscore.application.ports.input.experiments.process_next_experiment_arena_port import (
    ProcessNextExperimentArenaPort,
)
from evalscore.bootstrap import container
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_database_configuration import (  # noqa: E501
    PostgresDatabaseConfiguration,
)


class TestApplication:
    @pytest.mark.parametrize(
        ("consecutive_failures", "expected_delay"),
        [(1, 1.0), (2, 2.0), (10, 30.0), (20, 30.0)],
    )
    def test_when_processing_fails_expect_bounded_exponential_backoff(
        self, consecutive_failures: int, expected_delay: float
    ) -> None:
        assert main._backoff_seconds(consecutive_failures) == expected_delay

    async def test_when_processing_fails_expect_supervisor_retries_after_backoff(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(main, "_BACKOFF_BASE_SECONDS", 0.001)
        retried = asyncio.Event()
        attempts = 0

        async def step() -> None:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise RuntimeError("provider unavailable")
            retried.set()

        task = asyncio.create_task(main._supervise("test", step, idle_poll_seconds=60))
        await retried.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        assert attempts == 2

    async def test_when_lifespan_closes_expect_worker_task_cancelled_and_database_disposed(
        self, configured_injector: Injector, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture
    ) -> None:
        monkeypatch.setattr(container, "_injector", configured_injector)
        monkeypatch.setenv("WORKER_IDLE_POLL_SECONDS", "0.05")
        process_evaluation_runs = mocker.patch.object(main, "_process_evaluation_runs")
        process_arenas = mocker.patch.object(main, "_process_experiment_arenas")
        process_optimizations = mocker.patch.object(main, "_process_prompt_optimizations")
        database_configuration = configured_injector.inject(PostgresDatabaseConfiguration)
        dispose = mocker.patch.object(database_configuration, "dispose")
        application = main.create_application()

        async with application.router.lifespan_context(application):
            await asyncio.sleep(0)

        process_evaluation_runs.assert_awaited_once_with(
            configured_injector.inject(ProcessNextEvaluationRunPort), 0.05
        )
        process_arenas.assert_awaited_once_with(
            configured_injector.inject(ProcessNextExperimentArenaPort), 0.05
        )
        process_optimizations.assert_awaited_once()
        dispose.assert_awaited_once()

    async def test_when_token_is_missing_expect_unauthorized_problem_without_provider_calls(
        self, configured_injector: Injector, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(container, "_injector", configured_injector)
        application = main.create_application()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="https://test"
        ) as client:
            response = await client.get("/v1/evaluations")

        assert response.status_code == 401
        assert response.headers["content-type"] == "application/problem+json"
        assert response.json()["detail"] == "A valid bearer token is required."

    async def test_when_health_is_probed_without_token_expect_liveness_served(
        self, configured_injector: Injector, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(container, "_injector", configured_injector)
        application = main.create_application()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="https://test"
        ) as client:
            response = await client.get("/health/live")

        assert response.status_code == 200
        assert response.json() == {"status": "UP", "checks": []}

    @pytest.mark.parametrize(
        ("allowed_origins", "expected_origin"),
        [('["https://ui.example"]', "https://ui.example"), ("[]", None)],
        ids=["configured-origin", "cors-disabled"],
    )
    @pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
    async def test_when_browser_sends_preflight_expect_cors_only_for_allowed_origins(
        self,
        configured_injector: Injector,
        monkeypatch: pytest.MonkeyPatch,
        allowed_origins: str,
        expected_origin: str | None,
        method: str,
    ) -> None:
        monkeypatch.setattr(container, "_injector", configured_injector)
        monkeypatch.setenv("CORS_ALLOWED_ORIGINS", allowed_origins)
        application = main.create_application()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="https://test"
        ) as client:
            response = await client.options(
                "/v1/evaluations",
                headers={
                    "Origin": "https://ui.example",
                    "Access-Control-Request-Method": method,
                    "Access-Control-Request-Headers": "authorization",
                },
            )

        assert response.headers.get("access-control-allow-origin") == expected_origin
        if expected_origin is not None:
            assert response.status_code == 200
