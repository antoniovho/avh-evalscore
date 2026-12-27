"""SQLAlchemy repository for Experiment persistence DTOs."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, exists, or_, select

from evalscore.application.queries.experiments import ExperimentSortBy, ListExperimentsQuery
from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.experiments.arena_execution import ARENA_LEASE
from evalscore.infrastructure.adapters.output.commons.persistence.pagination import read_page
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.dtos.evaluation_run_dto import (  # noqa: E501
    EvaluationRunRecord,
)
from evalscore.infrastructure.adapters.output.experiments.persistence.dtos.experiment_dto import (
    ExperimentRecord,
    ExperimentVariantRecord,
)

_PENDING_RUN_STATUSES = ("CREATED", "RUNNING")


@dataclass(frozen=True)
class StoredVariant:
    """A variant row together with the live status of its run."""

    record: ExperimentVariantRecord
    run_status: str


@dataclass(frozen=True)
class StoredExperiment:
    """An experiment row together with its ordered variants."""

    record: ExperimentRecord
    variants: tuple[StoredVariant, ...]


class ExperimentRepository:
    """Persist and retrieve Experiment DTOs without exposing domain objects."""

    def __init__(self, session_provider: PostgresSessionProvider) -> None:
        self._session_provider = session_provider

    async def create(
        self,
        record: ExperimentRecord,
        variants: Sequence[ExperimentVariantRecord],
        runs: Sequence[EvaluationRunRecord],
    ) -> StoredExperiment:
        """Insert the runs, the experiment and its variants in one transaction."""
        async with self._session_provider.session() as session, session.begin():
            session.add_all(runs)
            await session.flush()
            session.add(record)
            await session.flush()
            session.add_all(variants)
            await session.flush()
            statuses = {run.id: run.status for run in runs}
            return StoredExperiment(
                record=record,
                variants=tuple(
                    StoredVariant(variant, statuses[variant.run_id]) for variant in variants
                ),
            )

    async def save_arena(
        self, record: ExperimentRecord, *, claimed_at: datetime | None = None
    ) -> StoredExperiment | None:
        """Update the arena state of an existing experiment."""
        async with self._session_provider.session() as session, session.begin():
            persisted = await session.get(ExperimentRecord, record.id, with_for_update=True)
            if persisted is None:
                return None
            if claimed_at is not None and (
                persisted.arena_status != "RUNNING" or persisted.updated_at != claimed_at
            ):
                variants = await self._variants(session, (persisted.id,))
                return StoredExperiment(persisted, variants.get(persisted.id, ()))
            persisted.arena_status = record.arena_status
            persisted.arena_error = record.arena_error
            persisted.arena_matches = record.arena_matches
            persisted.updated_at = record.updated_at
            await session.flush()
            variants = await self._variants(session, (persisted.id,))
            return StoredExperiment(persisted, variants.get(persisted.id, ()))

    async def find_by_id(self, identifier: UUID) -> StoredExperiment | None:
        async with self._session_provider.session() as session:
            record = await session.get(ExperimentRecord, identifier)
            if record is None:
                return None
            variants = await self._variants(session, (record.id,))
            return StoredExperiment(record, variants.get(record.id, ()))

    async def find_page(self, query: ListExperimentsQuery) -> tuple[list[StoredExperiment], int]:
        sort_column = {
            ExperimentSortBy.CREATED_AT: ExperimentRecord.created_at,
            ExperimentSortBy.NAME: ExperimentRecord.name,
        }[query.sort_by]
        ordering = sort_column.desc() if query.order is SortOrder.DESC else sort_column.asc()
        statement = select(ExperimentRecord)
        if query.evaluation_id is not None:
            statement = statement.where(ExperimentRecord.evaluation_id == query.evaluation_id)
        statement = statement.order_by(
            ordering, ExperimentRecord.created_at.desc(), ExperimentRecord.id.desc()
        )
        records, total = await read_page(
            self._session_provider, statement, query.offset, query.limit
        )
        if not records:
            return [], total
        async with self._session_provider.session() as session:
            variants = await self._variants(session, tuple(record.id for record in records))
        return [StoredExperiment(record, variants.get(record.id, ())) for record in records], total

    async def claim_next_pending_arena(self, started_at: datetime) -> StoredExperiment | None:
        """Lock the oldest pending arena whose variant runs all reached a terminal state."""
        unfinished_run = exists().where(
            ExperimentVariantRecord.experiment_id == ExperimentRecord.id,
            EvaluationRunRecord.id == ExperimentVariantRecord.run_id,
            EvaluationRunRecord.status.in_(_PENDING_RUN_STATUSES),
        )
        statement = (
            select(ExperimentRecord)
            .where(
                or_(
                    ExperimentRecord.arena_status == "PENDING",
                    and_(
                        ExperimentRecord.arena_status == "RUNNING",
                        ExperimentRecord.updated_at <= started_at - ARENA_LEASE,
                    ),
                ),
                ~unfinished_run,
            )
            .order_by(ExperimentRecord.created_at, ExperimentRecord.id)
            .with_for_update(skip_locked=True, of=ExperimentRecord)
            .limit(1)
        )
        async with self._session_provider.session() as session, session.begin():
            record = await session.scalar(statement)
            if record is None:
                return None
            record.arena_status = "RUNNING"
            record.updated_at = started_at
            await session.flush()
            variants = await self._variants(session, (record.id,))
            return StoredExperiment(record, variants.get(record.id, ()))

    @staticmethod
    async def _variants(
        session, experiment_ids: Sequence[UUID]
    ) -> dict[UUID, tuple[StoredVariant, ...]]:
        statement = (
            select(ExperimentVariantRecord, EvaluationRunRecord.status)
            .join(EvaluationRunRecord, EvaluationRunRecord.id == ExperimentVariantRecord.run_id)
            .where(ExperimentVariantRecord.experiment_id.in_(experiment_ids))
            .order_by(ExperimentVariantRecord.experiment_id, ExperimentVariantRecord.position)
        )
        grouped: dict[UUID, list[StoredVariant]] = {}
        for variant, status in (await session.execute(statement)).all():
            grouped.setdefault(variant.experiment_id, []).append(StoredVariant(variant, status))
        return {identifier: tuple(variants) for identifier, variants in grouped.items()}
