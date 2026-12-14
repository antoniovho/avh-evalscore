import os

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Connection, inspect, text
from sqlalchemy.ext.asyncio import create_async_engine

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.base import (
    DATABASE_SCHEMA,
    Base,
)
from tests.integration.conftest import run_alembic

pytestmark = pytest.mark.integration

TABLES = {"evaluations", "evaluation_cases", "evaluation_runs", "evaluation_results"}


@pytest.fixture
async def connection():
    if os.environ.get("EVALSCORE_RUN_DB_INTEGRATION") != "1":
        pytest.skip("set EVALSCORE_RUN_DB_INTEGRATION=1 to run database integration tests")
    database_url = os.environ.get("EVALSCORE_INTEGRATION_DATABASE_URL")
    if database_url is None or not database_url.endswith("_test"):
        pytest.fail("EVALSCORE_INTEGRATION_DATABASE_URL must point to a '_test' database")
    engine = create_async_engine(database_url)
    try:
        async with engine.connect() as connection:
            await connection.execute(text(f"DROP SCHEMA IF EXISTS {DATABASE_SCHEMA} CASCADE"))
            await connection.commit()
            yield connection
            await connection.execute(text(f"DROP SCHEMA IF EXISTS {DATABASE_SCHEMA} CASCADE"))
            await connection.commit()
    finally:
        await engine.dispose()


def _schema_differences(connection: Connection) -> list[object]:
    context = MigrationContext.configure(
        connection,
        opts={
            "include_schemas": True,
            "include_name": lambda name, type_, _parent: (
                type_ != "schema" or name == DATABASE_SCHEMA
            ),
            "include_object": lambda _obj, name, type_, _reflected, _compare: (
                type_ != "table" or name != "alembic_version"
            ),
            "compare_type": True,
            "compare_server_default": False,
        },
    )
    return compare_metadata(context, Base.metadata)


def _tables(connection: Connection) -> set[str]:
    return set(inspect(connection).get_table_names(schema=DATABASE_SCHEMA))


async def test_when_migrated_to_head_expect_schema_matching_orm_metadata(connection) -> None:
    await connection.run_sync(run_alembic, "upgrade", "head")
    await connection.commit()

    differences = await connection.run_sync(_schema_differences)

    assert differences == []
    assert await connection.run_sync(_tables) == TABLES | {"alembic_version"}


async def test_when_downgraded_to_base_expect_application_tables_removed(connection) -> None:
    await connection.run_sync(run_alembic, "upgrade", "head")
    await connection.commit()

    await connection.run_sync(run_alembic, "downgrade", "base")
    await connection.commit()

    assert await connection.run_sync(_tables) == {"alembic_version"}
