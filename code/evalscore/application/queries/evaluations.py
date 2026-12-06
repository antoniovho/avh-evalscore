from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.evaluations.evaluation import Evaluation, TargetKind
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase, EvaluationCaseKind


class EvaluationSortBy(StrEnum):
    """Whitelisted ordering fields for evaluation suites."""

    NAME = "NAME"
    CREATED_AT = "CREATED_AT"
    UPDATED_AT = "UPDATED_AT"


class EvaluationCaseSortBy(StrEnum):
    """Whitelisted ordering fields for evaluation cases."""

    CREATED_AT = "CREATED_AT"
    UPDATED_AT = "UPDATED_AT"


@dataclass(frozen=True)
class ListEvaluationsQuery:
    """Selection and paging criteria for evaluation definitions."""

    offset: int
    limit: int
    sort_by: EvaluationSortBy = EvaluationSortBy.CREATED_AT
    order: SortOrder = SortOrder.DESC
    name: str | None = None
    target_kind: TargetKind | None = None


@dataclass(frozen=True)
class ListEvaluationCasesQuery:
    """Selection and paging criteria for cases owned by one evaluation."""

    evaluation_id: UUID
    offset: int
    limit: int
    sort_by: EvaluationCaseSortBy = EvaluationCaseSortBy.CREATED_AT
    order: SortOrder = SortOrder.DESC
    kind: EvaluationCaseKind | None = None


@dataclass(frozen=True)
class EvaluationPage:
    """A stable, offset-based page of evaluation definitions."""

    data: tuple[Evaluation, ...]
    offset: int
    limit: int
    total: int


@dataclass(frozen=True)
class EvaluationCasePage:
    """A stable, offset-based page of evaluation cases."""

    data: tuple[EvaluationCase, ...]
    offset: int
    limit: int
    total: int
