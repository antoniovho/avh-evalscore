from collections.abc import Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from evalscore.application.queries.experiments import ExperimentPage, ListExperimentsQuery
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun
from evalscore.domain.model.experiments.experiment import Experiment


class ExperimentRepositoryPort(Protocol):
    """Persistence contract for experiments; variant run statuses are read live."""

    async def create(self, experiment: Experiment, runs: Sequence[EvaluationRun]) -> Experiment:
        """Persist a new experiment together with its variant runs, atomically."""
        ...

    async def save(
        self, experiment: Experiment, *, claimed_at: datetime | None = None
    ) -> Experiment:
        """Persist arena state only if the optional claim still owns the work."""
        ...

    async def find_by_id(self, identifier: UUID) -> Experiment | None:
        """Find one experiment with the current status of its variant runs."""
        ...

    async def find_page(self, query: ListExperimentsQuery) -> ExperimentPage:
        """Find a filtered, ordered page of experiments and its matching total."""
        ...

    async def claim_next_pending_arena(self, started_at: datetime) -> Experiment | None:
        """Atomically mark as running the oldest pending arena whose runs all finished."""
        ...
