"""Application persistence adapter for experiments."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from evalscore.application.ports.output.persistence.experiments.experiment_repository_port import (  # noqa: E501
    ExperimentRepositoryPort,
)
from evalscore.application.queries.experiments import ExperimentPage, ListExperimentsQuery
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.experiments.experiment import Experiment
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.mappers.evaluation_run_persistence_mapper import (  # noqa: E501
    run_to_record,
)
from evalscore.infrastructure.adapters.output.experiments.persistence.mappers.experiment_persistence_mapper import (  # noqa: E501
    experiment_from_stored,
    experiment_to_record,
    variants_to_records,
)
from evalscore.infrastructure.adapters.output.experiments.persistence.repositories.experiment_repository import (  # noqa: E501
    ExperimentRepository,
)


class ExperimentPersistenceAdapter(ExperimentRepositoryPort):
    """Adapt the Experiment persistence port to its PostgreSQL repository."""

    def __init__(self, repository: ExperimentRepository) -> None:
        self._repository = repository

    async def create(self, experiment: Experiment, runs: Sequence[EvaluationRun]) -> Experiment:
        stored = await self._repository.create(
            experiment_to_record(experiment),
            variants_to_records(experiment),
            [run_to_record(run) for run in runs],
        )
        return experiment_from_stored(stored)

    async def save(
        self, experiment: Experiment, *, claimed_at: datetime | None = None
    ) -> Experiment:
        stored = await self._repository.save_arena(
            experiment_to_record(experiment), claimed_at=claimed_at
        )
        if stored is None:
            raise EntityNotFoundError("Experiment", str(experiment.identifier))
        return experiment_from_stored(stored)

    async def find_by_id(self, identifier: UUID) -> Experiment | None:
        stored = await self._repository.find_by_id(identifier)
        return experiment_from_stored(stored) if stored is not None else None

    async def find_page(self, query: ListExperimentsQuery) -> ExperimentPage:
        stored, total = await self._repository.find_page(query)
        return ExperimentPage(
            data=tuple(experiment_from_stored(item) for item in stored),
            offset=query.offset,
            limit=query.limit,
            total=total,
        )

    async def claim_next_pending_arena(self, started_at: datetime) -> Experiment | None:
        stored = await self._repository.claim_next_pending_arena(started_at)
        return experiment_from_stored(stored) if stored is not None else None
