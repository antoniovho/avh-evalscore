"""ASGI application factory for Evalscore."""

import asyncio
import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from avh_evalscore_server.apis.catalog_api import router as catalog_api_router
from avh_evalscore_server.apis.comparisons_api import router as comparisons_api_router
from avh_evalscore_server.apis.evaluation_runs_api import router as evaluation_runs_api_router
from avh_evalscore_server.apis.evaluations_api import router as evaluations_api_router
from avh_evalscore_server.apis.experiments_api import router as experiments_api_router
from avh_evalscore_server.apis.health_api import router as health_api_router
from avh_evalscore_server.apis.imported_traces_api import router as imported_traces_api_router
from avh_evalscore_server.apis.prompt_optimizations_api import (
    router as prompt_optimizations_api_router,
)
from avh_evalscore_server.apis.prompts_api import router as prompts_api_router
from avh_evalscore_server.apis.reliability_api import router as reliability_api_router
from avh_evalscore_server.security_api import get_token_bearerAuth
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from evalscore.application.ports.input.evaluation_runs.process_next_evaluation_run_port import (
    ProcessNextEvaluationRunPort,
)
from evalscore.application.ports.input.experiments.process_next_experiment_arena_port import (
    ProcessNextExperimentArenaPort,
)
from evalscore.application.ports.input.optimizations.process_next_prompt_optimization_port import (
    ProcessNextPromptOptimizationPort,
)
from evalscore.bootstrap.container import get_injector
from evalscore.config import AuthSettings, CorsSettings, WorkerSettings
from evalscore.infrastructure.adapters.input.http.request_limits import ImportBodyLimitMiddleware
from evalscore.infrastructure.adapters.input.http.security import (
    JwtAuthenticationMiddleware,
    SecurityHeadersMiddleware,
    create_authenticator,
    require_authenticated_request,
)

# Importing these classes registers their generated-API base subclasses.  The
# generated routers instantiate the registered controller at request time.
from evalscore.infrastructure.adapters.input.rest.catalog import catalog_controller  # noqa: F401, E402
from evalscore.infrastructure.adapters.input.rest.comparisons import comparisons_controller  # noqa: F401, E402
from evalscore.infrastructure.adapters.input.rest.evaluation_runs import evaluation_runs_controller  # noqa: F401, E402
from evalscore.infrastructure.adapters.input.rest.evaluations import evaluations_controller  # noqa: F401, E402
from evalscore.infrastructure.adapters.input.rest.exceptions.exception_handler import (
    register_exception_handlers,
)
from evalscore.infrastructure.adapters.input.rest.experiments import experiments_controller  # noqa: F401, E402
from evalscore.infrastructure.adapters.input.rest.health import health_controller  # noqa: F401, E402
from evalscore.infrastructure.adapters.input.rest.optimizations import (
    prompt_optimizations_controller,  # noqa: F401
)
from evalscore.infrastructure.adapters.input.rest.prompts import prompts_controller  # noqa: F401, E402
from evalscore.infrastructure.adapters.input.rest.reliability import reliability_controller  # noqa: F401, E402
from evalscore.infrastructure.adapters.input.rest.traces import imported_traces_controller  # noqa: F401
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_database_configuration import (  # noqa: E501
    PostgresDatabaseConfiguration,
)

logger = logging.getLogger(__name__)

_BACKOFF_BASE_SECONDS = 1.0
_BACKOFF_MAX_SECONDS = 30.0
_BACKOFF_MAX_DOUBLINGS = 10

# Load local settings before the dependency container or worker is initialized.
# Existing process environment variables keep precedence over values in .env.
load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)


def _backoff_seconds(consecutive_failures: int) -> float:
    """Return a bounded exponential delay for consecutive worker failures."""
    return min(
        _BACKOFF_BASE_SECONDS * 2 ** min(consecutive_failures - 1, _BACKOFF_MAX_DOUBLINGS),
        _BACKOFF_MAX_SECONDS,
    )


async def _supervise(
    name: str,
    step: Callable[[], Awaitable[object | None]],
    idle_poll_seconds: float,
) -> None:
    """Run durable work until cancelled, idling when empty and backing off on errors."""
    consecutive_failures = 0
    while True:
        try:
            processed = await step()
        except Exception:
            consecutive_failures += 1
            delay = _backoff_seconds(consecutive_failures)
            logger.exception(
                "Worker '%s' failed %d consecutive time(s); retrying in %.1f seconds.",
                name,
                consecutive_failures,
                delay,
            )
            await asyncio.sleep(delay)
            continue

        consecutive_failures = 0
        if processed is None:
            await asyncio.sleep(idle_poll_seconds)


async def _process_evaluation_runs(
    processor: ProcessNextEvaluationRunPort, idle_poll_seconds: float
) -> None:
    """Claim and process persisted evaluation runs without retaining HTTP request state."""
    await _supervise("evaluation-runs", processor.execute, idle_poll_seconds)


async def _process_experiment_arenas(
    processor: ProcessNextExperimentArenaPort, idle_poll_seconds: float
) -> None:
    """Judge pending experiment arenas once all their variant runs have finished."""
    await _supervise("experiment-arenas", processor.execute, idle_poll_seconds)


async def _process_prompt_optimizations(
    processor: ProcessNextPromptOptimizationPort, idle_poll_seconds: float
) -> None:
    await _supervise("prompt-optimizations", processor.execute, idle_poll_seconds)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    """Start durable work processing and release infrastructure on shutdown."""
    injector = get_injector()
    worker_settings = WorkerSettings()
    processor = injector.inject(ProcessNextEvaluationRunPort)
    arena_processor = injector.inject(ProcessNextExperimentArenaPort)
    optimizer = injector.inject(ProcessNextPromptOptimizationPort)
    worker_tasks = (
        asyncio.create_task(
            _process_prompt_optimizations(optimizer, worker_settings.idle_poll_seconds),
            name="prompt-optimization-worker",
        ),
        asyncio.create_task(
            _process_evaluation_runs(processor, worker_settings.idle_poll_seconds),
            name="evaluation-run-worker",
        ),
        asyncio.create_task(
            _process_experiment_arenas(arena_processor, worker_settings.idle_poll_seconds),
            name="experiment-arena-worker",
        ),
    )
    try:
        yield
    finally:
        for worker_task in worker_tasks:
            worker_task.cancel()
        for worker_task in worker_tasks:
            with suppress(asyncio.CancelledError):
                await worker_task
        database_configuration = injector.inject(PostgresDatabaseConfiguration)
        await database_configuration.dispose()


def create_application() -> FastAPI:
    """Create the configured ASGI application without exposing secret configuration."""
    application = FastAPI(
        title="Evalscore",
        version="0.6.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )
    # Added first so it runs after authentication, closest to the endpoint.
    application.add_middleware(ImportBodyLimitMiddleware)
    application.add_middleware(SecurityHeadersMiddleware)
    auth = AuthSettings()
    application.dependency_overrides[get_token_bearerAuth] = require_authenticated_request
    application.add_middleware(
        JwtAuthenticationMiddleware,
        authenticator=create_authenticator(auth),
        ingestion_api_key=auth.ingestion_api_key.get_secret_value()
        if auth.ingestion_api_key
        else None,
        ingestion_header=auth.ingestion_header,
    )
    cors = CorsSettings()
    if cors.allowed_origins:
        # Added last so it runs first and answers preflights before authentication.
        application.add_middleware(
            CORSMiddleware,
            allow_origins=cors.allowed_origins,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
        )
    register_exception_handlers(application)
    application.include_router(evaluations_api_router)
    application.include_router(evaluation_runs_api_router)
    application.include_router(prompts_api_router)
    application.include_router(prompt_optimizations_api_router)
    application.include_router(experiments_api_router)
    application.include_router(comparisons_api_router)
    application.include_router(reliability_api_router)
    application.include_router(catalog_api_router)
    application.include_router(imported_traces_api_router)
    application.include_router(health_api_router)
    return application
