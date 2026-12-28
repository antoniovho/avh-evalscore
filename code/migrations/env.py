"""Alembic environment: apply Evalscore migrations to PostgreSQL.

The URL comes from the DATABASE_* settings. Tests and tools may pass an open
synchronous connection through ``config.attributes["connection"]`` instead.
"""

import asyncio

from alembic import context
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import create_async_engine

from evalscore.config import PostgresDatabaseSettings
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.base import (
    DATABASE_SCHEMA,
    Base,
)

# Importing the DTO modules registers every table in Base.metadata.
from evalscore.infrastructure.adapters.output.comparisons.persistence.dtos import (  # noqa: F401
    comparison_dto,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.dtos import (  # noqa: F401
    evaluation_run_dto,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.dtos import (  # noqa: F401
    evaluation_dto,
)
from evalscore.infrastructure.adapters.output.experiments.persistence.dtos import (  # noqa: F401
    experiment_dto,
)
from evalscore.infrastructure.adapters.output.optimizations.persistence.dtos import (
    prompt_optimization_dto,  # noqa: F401
)
from evalscore.infrastructure.adapters.output.prompts.persistence.dtos import (  # noqa: F401
    prompt_dto,
)
from evalscore.infrastructure.adapters.output.reliability.persistence.dtos import annotation_dto  # noqa: F401
from evalscore.infrastructure.adapters.output.traces.persistence.dtos import imported_trace_dto  # noqa: F401


def _run_migrations(connection: Connection) -> None:
    # The version table lives in the application schema, which must exist first.
    connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {DATABASE_SCHEMA}"))
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        version_table_schema=DATABASE_SCHEMA,
        include_schemas=True,
        include_name=lambda name, type_, _parent: type_ != "schema" or name == DATABASE_SCHEMA,
        transaction_per_migration=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def _run_online() -> None:
    engine = create_async_engine(PostgresDatabaseSettings().connection_url)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(_run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("offline SQL generation is not supported; run against a database")

provided_connection = context.config.attributes.get("connection")
if provided_connection is not None:
    _run_migrations(provided_connection)
else:
    asyncio.run(_run_online())
