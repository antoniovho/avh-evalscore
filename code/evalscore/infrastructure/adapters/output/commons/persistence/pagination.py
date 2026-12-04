from collections.abc import Sequence

from sqlalchemy import Select, func

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)


async def read_page[Record](
    session_provider: PostgresSessionProvider,
    statement: Select[Record],
    offset: int,
    limit: int,
) -> tuple[Sequence[Record], int]:
    """Read the count and page from the same database snapshot."""
    async with session_provider.session() as session, session.begin():
        await session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        count = await session.execute(
            statement.order_by(None).with_only_columns(func.count(), maintain_column_froms=True)
        )
        total = count.scalar_one()
        records = (await session.scalars(statement.offset(offset).limit(limit))).all()
    return records, total
