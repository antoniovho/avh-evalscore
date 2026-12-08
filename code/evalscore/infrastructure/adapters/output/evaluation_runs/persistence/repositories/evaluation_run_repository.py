"""SQLAlchemy repository for durable Evaluation Run DTOs."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update

from evalscore.application.queries.evaluation_runs import (
    EvaluationResultSortBy,
    EvaluationRunSortBy,
    ListEvaluationCaseRunsQuery,
    ListEvaluationRunResultsQuery,
    ListEvaluationRunsQuery,
)
from evalscore.application.queries.pagination import SortOrder
from evalscore.infrastructure.adapters.output.commons.persistence.pagination import read_page
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.dtos.evaluation_run_dto import (  # noqa: E501
    EvaluationResultRecord,
    EvaluationRunRecord,
)


class EvaluationRunRepository:
    """Persist and retrieve Evaluation Run DTOs without exposing domain objects."""

    def __init__(self, session_provider: PostgresSessionProvider) -> None:
        self._session_provider = session_provider

    async def save(self, record: EvaluationRunRecord) -> EvaluationRunRecord:
        async with self._session_provider.session() as session:
            persisted = await session.get(EvaluationRunRecord, record.id)
            if persisted is None:
                session.add(record)
                persisted = record
            else:
                _apply_run(persisted, record)
            await session.commit()
        return persisted

    async def claim_next_created(self, started_at: datetime) -> EvaluationRunRecord | None:
        statement = (
            select(EvaluationRunRecord)
            .where(EvaluationRunRecord.status == "CREATED")
            .order_by(EvaluationRunRecord.created_at, EvaluationRunRecord.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        async with self._session_provider.session() as session, session.begin():
            record = await session.scalar(statement)
            if record is None:
                return None
            record.status = "RUNNING"
            record.started_at = started_at
            record.updated_at = started_at
            await session.flush()
            return record

    async def transition(
        self, record: EvaluationRunRecord, expected_statuses: tuple[str, ...]
    ) -> EvaluationRunRecord | None:
        async with self._session_provider.session() as session:
            statement = (
                update(EvaluationRunRecord)
                .where(
                    EvaluationRunRecord.id == record.id,
                    EvaluationRunRecord.status.in_(expected_statuses),
                )
                .values(
                    status=record.status,
                    started_at=record.started_at,
                    finished_at=record.finished_at,
                    error=record.error,
                    updated_at=record.updated_at,
                )
                .returning(EvaluationRunRecord)
            )
            transitioned = (await session.execute(statement)).scalar_one_or_none()
            if transitioned is not None:
                await session.commit()
                return transitioned
            return await session.get(EvaluationRunRecord, record.id)

    async def find_by_id(self, identifier: UUID) -> EvaluationRunRecord | None:
        async with self._session_provider.session() as session:
            return await session.get(EvaluationRunRecord, identifier)

    async def find_page(
        self, query: ListEvaluationRunsQuery | ListEvaluationCaseRunsQuery
    ) -> tuple[list[EvaluationRunRecord], int]:
        sort_column = {
            EvaluationRunSortBy.CREATED_AT: EvaluationRunRecord.created_at,
            EvaluationRunSortBy.STARTED_AT: func.coalesce(
                EvaluationRunRecord.started_at, EvaluationRunRecord.created_at
            ),
            EvaluationRunSortBy.FINISHED_AT: func.coalesce(
                EvaluationRunRecord.finished_at, EvaluationRunRecord.created_at
            ),
            EvaluationRunSortBy.STATUS: EvaluationRunRecord.status.collate("C"),
        }[query.sort_by]
        ordering = sort_column.desc() if query.order is SortOrder.DESC else sort_column.asc()
        statement = select(EvaluationRunRecord).where(
            EvaluationRunRecord.evaluation_id == query.evaluation_id
        )
        if query.status is not None:
            statement = statement.where(EvaluationRunRecord.status == query.status.value)
        if isinstance(query, ListEvaluationCaseRunsQuery):
            statement = statement.where(
                EvaluationRunRecord.snapshot.contains({"cases": [{"id": str(query.case_id)}]})
            )
        statement = statement.order_by(
            ordering, EvaluationRunRecord.created_at.desc(), EvaluationRunRecord.id.desc()
        )
        return await read_page(self._session_provider, statement, query.offset, query.limit)

    async def find_results_page(
        self, query: ListEvaluationRunResultsQuery
    ) -> tuple[list[EvaluationResultRecord], int]:
        sort_column = {
            EvaluationResultSortBy.CREATED_AT: EvaluationResultRecord.created_at,
            EvaluationResultSortBy.SCORE: EvaluationResultRecord.score,
            EvaluationResultSortBy.ATTEMPT: EvaluationResultRecord.attempt,
        }[query.sort_by]
        ordering = sort_column.desc() if query.order is SortOrder.DESC else sort_column.asc()
        statement = select(EvaluationResultRecord).where(
            EvaluationResultRecord.run_id == query.run_id
        )
        if query.passed is not None:
            statement = statement.where(EvaluationResultRecord.passed == query.passed)
        if query.status is not None:
            statement = statement.where(EvaluationResultRecord.status == query.status.value)
        if query.case_id is not None:
            statement = statement.where(EvaluationResultRecord.case_id == query.case_id)
        if query.min_score is not None:
            statement = statement.where(EvaluationResultRecord.score >= query.min_score)
        if query.max_score is not None:
            statement = statement.where(EvaluationResultRecord.score <= query.max_score)
        statement = statement.order_by(
            ordering.nulls_last(),
            EvaluationResultRecord.case_id.asc(),
            EvaluationResultRecord.attempt.asc(),
        )
        return await read_page(self._session_provider, statement, query.offset, query.limit)

    async def count_results_by_status(self, run_ids: Sequence[UUID]) -> dict[UUID, dict[str, int]]:
        """Count persisted result statuses for each requested run."""
        if not run_ids:
            return {}
        statement = (
            select(
                EvaluationResultRecord.run_id,
                EvaluationResultRecord.status,
                func.count(),
            )
            .where(EvaluationResultRecord.run_id.in_(run_ids))
            .group_by(EvaluationResultRecord.run_id, EvaluationResultRecord.status)
        )
        counts: dict[UUID, dict[str, int]] = {}
        async with self._session_provider.session() as session:
            for run_id, status, count in (await session.execute(statement)).all():
                counts.setdefault(run_id, {})[status] = count
        return counts

    async def save_result(self, record: EvaluationResultRecord) -> EvaluationResultRecord:
        async with self._session_provider.session() as session:
            persisted = await session.get(EvaluationResultRecord, record.id)
            if persisted is None:
                session.add(record)
                persisted = record
                await session.commit()
            return persisted

    async def find_result(self, run_id: UUID, result_id: UUID) -> EvaluationResultRecord | None:
        statement = select(EvaluationResultRecord).where(
            EvaluationResultRecord.id == result_id,
            EvaluationResultRecord.run_id == run_id,
        )
        async with self._session_provider.session() as session:
            return await session.scalar(statement)

    async def list_results(self, run_id: UUID) -> list[EvaluationResultRecord]:
        statement = (
            select(EvaluationResultRecord)
            .where(EvaluationResultRecord.run_id == run_id)
            .order_by(EvaluationResultRecord.case_id, EvaluationResultRecord.attempt)
        )
        async with self._session_provider.session() as session:
            return list((await session.scalars(statement)).all())


def _apply_run(target: EvaluationRunRecord, source: EvaluationRunRecord) -> None:
    target.status = source.status
    target.started_at = source.started_at
    target.finished_at = source.finished_at
    target.error = source.error
    target.updated_at = source.updated_at
