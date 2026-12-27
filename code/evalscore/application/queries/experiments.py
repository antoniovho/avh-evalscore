from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.experiments.experiment import Experiment


class ExperimentSortBy(StrEnum):
    """Whitelisted ordering fields for experiments."""

    CREATED_AT = "CREATED_AT"
    NAME = "NAME"


@dataclass(frozen=True)
class ListExperimentsQuery:
    """Selection and paging criteria for experiments."""

    offset: int
    limit: int
    sort_by: ExperimentSortBy = ExperimentSortBy.CREATED_AT
    order: SortOrder = SortOrder.DESC
    evaluation_id: UUID | None = None


@dataclass(frozen=True)
class ExperimentPage:
    """A stable, offset-based page of experiments."""

    data: tuple[Experiment, ...]
    offset: int
    limit: int
    total: int
