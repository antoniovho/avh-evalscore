"""Fixtures for opt-in PostgreSQL integration tests.

The fixture is intentionally unable to connect to the normal development
database. It creates and tears down the service schema in a database whose
name ends with ``_test``.
"""

import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import Connection, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from evalscore.config import PostgresDatabaseSettings
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.base import (
    DATABASE_SCHEMA,
    Base,
)
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_database_configuration import (  # noqa: E501
    PostgresDatabaseConfiguration,
)

ALEMBIC_INI = Path(__file__).parents[2] / "alembic.ini"


def run_alembic(connection: Connection, action: str, revision: str) -> None:
    """Run an Alembic command on an open synchronous connection."""
    config = Config(ALEMBIC_INI)
    config.attributes["connection"] = connection
    getattr(command, action)(config, revision)


@pytest_asyncio.fixture(params=["orm", "migrations"])
async def integration_engine(request: pytest.FixtureRequest) -> AsyncIterator[AsyncEngine]:
    if os.environ.get("EVALSCORE_RUN_DB_INTEGRATION") != "1":
        pytest.skip("set EVALSCORE_RUN_DB_INTEGRATION=1 to run database integration tests")
    database_url = os.environ.get("EVALSCORE_INTEGRATION_DATABASE_URL")
    if database_url is None:
        pytest.fail("EVALSCORE_INTEGRATION_DATABASE_URL is required for integration tests")
    database_name = make_url(database_url).database
    if database_name is None or not database_name.endswith("_test"):
        pytest.fail("the integration database name must end in '_test'")

    engine = create_async_engine(database_url)
    try:
        async with engine.begin() as connection:
            await connection.execute(text(f"DROP SCHEMA IF EXISTS {DATABASE_SCHEMA} CASCADE"))
            if request.param == "orm":
                await connection.execute(text(f"CREATE SCHEMA {DATABASE_SCHEMA}"))
                await connection.run_sync(Base.metadata.create_all)
            else:
                await connection.run_sync(run_alembic, "upgrade", "head")
        yield engine
    finally:
        try:
            async with engine.begin() as connection:
                await connection.execute(text(f"DROP SCHEMA IF EXISTS {DATABASE_SCHEMA} CASCADE"))
        finally:
            await engine.dispose()


@pytest_asyncio.fixture
async def integration_database(
    integration_engine: AsyncEngine,
) -> AsyncIterator[PostgresDatabaseConfiguration]:
    url = integration_engine.url
    assert url.host is not None and url.database is not None and url.username is not None
    database = PostgresDatabaseConfiguration(
        PostgresDatabaseSettings(
            _env_file=None,
            host=url.host,
            port=url.port or 5432,
            name=url.database,
            user=url.username,
            password=SecretStr(url.password or ""),
        )
    )
    try:
        yield database
    finally:
        await database.dispose()
