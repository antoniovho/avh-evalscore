"""SQLAlchemy repository for Evaluation persistence DTOs."""

from uuid import UUID

from sqlalchemy import select

from evalscore.application.queries.evaluations import (
    EvaluationCaseSortBy,
    EvaluationSortBy,
    ListEvaluationCasesQuery,
    ListEvaluationsQuery,
)
from evalscore.application.queries.pagination import SortOrder
from evalscore.infrastructure.adapters.output.commons.persistence.pagination import read_page
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.dtos.evaluation_dto import (
    EvaluationCaseRecord,
    EvaluationRecord,
)


class EvaluationRepository:
    """Persist and retrieve Evaluation DTOs without exposing domain objects."""

    def __init__(self, session_provider: PostgresSessionProvider) -> None:
        self._session_provider = session_provider

    async def save(self, record: EvaluationRecord) -> EvaluationRecord:
        async with self._session_provider.session() as session:
            persisted = await session.get(EvaluationRecord, record.id)
            if persisted is None:
                session.add(record)
                persisted = record
            else:
                _apply_evaluation(persisted, record)
            await session.commit()
        return persisted

    async def find_by_id(self, identifier: UUID) -> EvaluationRecord | None:
        async with self._session_provider.session() as session:
            return await session.get(EvaluationRecord, identifier)

    async def find_page(self, query: ListEvaluationsQuery) -> tuple[list[EvaluationRecord], int]:
        sort_column = {
            EvaluationSortBy.NAME: EvaluationRecord.name,
            EvaluationSortBy.CREATED_AT: EvaluationRecord.created_at,
            EvaluationSortBy.UPDATED_AT: EvaluationRecord.updated_at,
        }[query.sort_by]
        ordering = sort_column.desc() if query.order is SortOrder.DESC else sort_column.asc()
        statement = select(EvaluationRecord)
        if query.name is not None:
            statement = statement.where(
                EvaluationRecord.name.icontains(query.name, autoescape=True)
            )
        if query.target_kind is not None:
            statement = statement.where(
                EvaluationRecord.target["kind"].astext == query.target_kind.value
            )
        statement = statement.order_by(
            ordering, EvaluationRecord.created_at.desc(), EvaluationRecord.id.desc()
        )
        return await read_page(self._session_provider, statement, query.offset, query.limit)

    async def save_case(self, record: EvaluationCaseRecord) -> EvaluationCaseRecord:
        async with self._session_provider.session() as session:
            persisted = await session.get(EvaluationCaseRecord, record.id)
            if persisted is None:
                session.add(record)
                persisted = record
            else:
                _apply_case(persisted, record)
            await session.commit()
        return persisted

    async def save_cases(self, records: list[EvaluationCaseRecord]) -> list[EvaluationCaseRecord]:
        async with self._session_provider.session() as session:
            session.add_all(records)
            await session.commit()
        return records

    async def list_cases(self, evaluation_id: UUID) -> list[EvaluationCaseRecord]:
        statement = (
            select(EvaluationCaseRecord)
            .where(EvaluationCaseRecord.evaluation_id == evaluation_id)
            .order_by(EvaluationCaseRecord.created_at, EvaluationCaseRecord.id)
        )
        async with self._session_provider.session() as session:
            return list((await session.scalars(statement)).all())

    async def find_case_by_id(
        self, evaluation_id: UUID, case_id: UUID
    ) -> EvaluationCaseRecord | None:
        statement = select(EvaluationCaseRecord).where(
            EvaluationCaseRecord.id == case_id,
            EvaluationCaseRecord.evaluation_id == evaluation_id,
        )
        async with self._session_provider.session() as session:
            return await session.scalar(statement)

    async def find_cases_page(
        self, query: ListEvaluationCasesQuery
    ) -> tuple[list[EvaluationCaseRecord], int]:
        sort_column = {
            EvaluationCaseSortBy.CREATED_AT: EvaluationCaseRecord.created_at,
            EvaluationCaseSortBy.UPDATED_AT: EvaluationCaseRecord.updated_at,
        }[query.sort_by]
        ordering = sort_column.desc() if query.order is SortOrder.DESC else sort_column.asc()
        statement = select(EvaluationCaseRecord).where(
            EvaluationCaseRecord.evaluation_id == query.evaluation_id
        )
        if query.kind is not None:
            statement = statement.where(EvaluationCaseRecord.kind == query.kind.value)
        statement = statement.order_by(
            ordering, EvaluationCaseRecord.created_at.asc(), EvaluationCaseRecord.id.asc()
        )
        return await read_page(self._session_provider, statement, query.offset, query.limit)


def _apply_evaluation(target: EvaluationRecord, source: EvaluationRecord) -> None:
    target.name = source.name
    target.description = source.description
    target.target = source.target
    target.scorecard = source.scorecard
    target.repetitions = source.repetitions
    target.concurrency = source.concurrency
    target.updated_at = source.updated_at


def _apply_case(target: EvaluationCaseRecord, source: EvaluationCaseRecord) -> None:
    target.kind = source.kind
    target.input = source.input
    target.messages = source.messages
    target.expected_output = source.expected_output
    target.trajectory = source.trajectory
    target.variables = source.variables
    target.context = source.context
    target.retrieval_context = source.retrieval_context
    target.expected_tools = source.expected_tools
    target.tags = source.tags
    target.updated_at = source.updated_at
