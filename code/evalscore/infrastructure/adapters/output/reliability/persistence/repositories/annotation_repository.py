"""Atomic annotation replacement and run-scoped reads."""

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.dtos.evaluation_run_dto import (  # noqa: E501
    EvaluationResultRecord,
    EvaluationRunRecord,
)
from evalscore.infrastructure.adapters.output.reliability.persistence.dtos.annotation_dto import (
    AnnotationRecord,
)


class AnnotationRepository:
    def __init__(self, session_provider: PostgresSessionProvider) -> None:
        self._session_provider = session_provider

    async def find(self, result_id: UUID, metric_id: str) -> AnnotationRecord | None:
        async with self._session_provider.session() as session:
            return await session.get(AnnotationRecord, (result_id, metric_id))

    async def upsert(self, record: AnnotationRecord) -> AnnotationRecord:
        table = AnnotationRecord.__table__
        values = {column.name: getattr(record, column.name) for column in table.columns}
        statement = insert(table).values(values)
        statement = statement.on_conflict_do_update(
            index_elements=[table.c.result_id, table.c.metric_id],
            set_={
                name: statement.excluded[name]
                for name in values
                if name not in {"result_id", "metric_id"}
            },
        )
        async with self._session_provider.session() as session, session.begin():
            await session.execute(statement)
        return record

    async def delete(self, result_id: UUID, metric_id: str) -> bool:
        statement = (
            delete(AnnotationRecord)
            .where(AnnotationRecord.result_id == result_id, AnnotationRecord.metric_id == metric_id)
            .returning(AnnotationRecord.result_id)
        )
        async with self._session_provider.session() as session, session.begin():
            return (await session.execute(statement)).first() is not None

    async def list_for_run(self, run_id: UUID) -> list[AnnotationRecord]:
        statement = (
            select(AnnotationRecord)
            .join(EvaluationResultRecord, EvaluationResultRecord.id == AnnotationRecord.result_id)
            .where(EvaluationResultRecord.run_id == run_id)
            .order_by(AnnotationRecord.result_id, AnnotationRecord.metric_id)
        )
        async with self._session_provider.session() as session:
            return list((await session.scalars(statement)).all())

    async def list_annotated_run_ids(self, evaluation_id: UUID) -> list[UUID]:
        statement = (
            select(EvaluationResultRecord.run_id)
            .join(AnnotationRecord, AnnotationRecord.result_id == EvaluationResultRecord.id)
            .join(EvaluationRunRecord, EvaluationRunRecord.id == EvaluationResultRecord.run_id)
            .where(EvaluationRunRecord.evaluation_id == evaluation_id)
            .distinct()
            .order_by(EvaluationResultRecord.run_id)
        )
        async with self._session_provider.session() as session:
            return list((await session.scalars(statement)).all())
