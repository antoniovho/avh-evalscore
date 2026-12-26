"""SQLAlchemy repositories for the per-evaluation baseline and gate policy DTOs."""

from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.base import Base
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.comparisons.persistence.dtos.comparison_dto import (
    EvaluationBaselineRecord,
    GatePolicyRecord,
)


class _EvaluationKeyedRepository[R: Base]:
    """Upsert, read and delete one row per evaluation."""

    _record_type: type[R]

    def __init__(self, session_provider: PostgresSessionProvider) -> None:
        self._session_provider = session_provider

    async def find(self, evaluation_id: UUID) -> R | None:
        """Return the row of an evaluation."""
        async with self._session_provider.session() as session:
            return await session.get(self._record_type, evaluation_id)

    async def upsert(self, record: R) -> R:
        """Insert the row, or replace every column of the existing one."""
        table = self._record_type.__table__
        values = {column.name: getattr(record, column.name) for column in table.columns}
        statement = insert(table).values(values)
        statement = statement.on_conflict_do_update(
            index_elements=[table.c.evaluation_id],
            set_={name: statement.excluded[name] for name in values if name != "evaluation_id"},
        )
        async with self._session_provider.session() as session, session.begin():
            await session.execute(statement)
        return record

    async def delete(self, evaluation_id: UUID) -> bool:
        """Delete the row of an evaluation; return whether it existed."""
        table = self._record_type.__table__
        statement = (
            delete(table)
            .where(table.c.evaluation_id == evaluation_id)
            .returning(table.c.evaluation_id)
        )
        async with self._session_provider.session() as session, session.begin():
            deleted = await session.execute(statement)
            return deleted.first() is not None


class EvaluationBaselineRepository(_EvaluationKeyedRepository[EvaluationBaselineRecord]):
    """Persist the baseline run of each evaluation."""

    _record_type = EvaluationBaselineRecord


class GatePolicyRepository(_EvaluationKeyedRepository[GatePolicyRecord]):
    """Persist the gate policy of each evaluation."""

    _record_type = GatePolicyRecord
