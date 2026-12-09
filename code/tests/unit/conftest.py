from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from opyoid import Injector

from evalscore.domain.domain_module import DomainModule
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_database_configuration import (  # noqa: E501
    PostgresDatabaseConfiguration,
)
from evalscore.infrastructure.infrastructure_module import InfrastructureModule


@pytest.fixture
def configured_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in {
        "DATABASE_HOST": "127.0.0.1",
        "DATABASE_PORT": "5432",
        "DATABASE_NAME": "evalscore_test",
        "DATABASE_USER": "postgres",
        "DATABASE_PASSWORD": "",
        "AUTH_ISSUER": "https://issuer.example",
        "AUTH_AUDIENCE": "evalscore",
        "AUTH_JWKS_URL": "https://issuer.example/jwks",
        "AUTH_MOCK_ENABLED": "false",
        "AUTH_MOCK_SUBJECT": "local-user",
        "PROVIDERS_LITELLM_PROFILES": "{}",
        "PROVIDERS_HTTP_TARGET_PROFILES": "{}",
        "PROVIDERS_AILLM_RUNTIME_PROFILES": "{}",
        "PROVIDERS_JUDGE_PROFILES": "{}",
        "CORS_ALLOWED_ORIGINS": "[]",
    }.items():
        monkeypatch.setenv(key, value)


@pytest_asyncio.fixture
async def configured_injector(configured_environment: None) -> AsyncIterator[Injector]:
    injector = Injector([DomainModule, InfrastructureModule])
    try:
        yield injector
    finally:
        await injector.inject(PostgresDatabaseConfiguration).dispose()
