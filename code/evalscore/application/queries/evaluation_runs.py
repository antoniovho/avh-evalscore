from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResult,
    EvaluationResultStatus,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus


class EvaluationRunSortBy(StrEnum):
    """Whitelisted ordering fields for evaluation runs."""

    CREATED_AT = "CREATED_AT"
    STARTED_AT = "STARTED_AT"
    FINISHED_AT = "FINISHED_AT"
    STATUS = "STATUS"


class EvaluationResultSortBy(StrEnum):
    """Whitelisted ordering fields for evaluation results."""

    CREATED_AT = "CREATED_AT"
    SCORE = "SCORE"
    ATTEMPT = "ATTEMPT"


@dataclass(frozen=True)
class ListEvaluationRunsQuery:
    """Selection and paging criteria for runs of one evaluation."""

    evaluation_id: UUID
    offset: int
    limit: int
    sort_by: EvaluationRunSortBy = EvaluationRunSortBy.CREATED_AT
    order: SortOrder = SortOrder.DESC
    status: EvaluationRunStatus | None = None


@dataclass(frozen=True)
class ListEvaluationCaseRunsQuery:
    """Selection and paging criteria for runs containing one owned case."""

    evaluation_id: UUID
    case_id: UUID
    offset: int
    limit: int
    sort_by: EvaluationRunSortBy = EvaluationRunSortBy.CREATED_AT
    order: SortOrder = SortOrder.DESC
    status: EvaluationRunStatus | None = None


@dataclass(frozen=True)
class ListEvaluationRunResultsQuery:
    """Selection and paging criteria for immutable results of one run."""

    run_id: UUID
    offset: int
    limit: int
    sort_by: EvaluationResultSortBy = EvaluationResultSortBy.CREATED_AT
    order: SortOrder = SortOrder.DESC
    passed: bool | None = None
    status: EvaluationResultStatus | None = None
    case_id: UUID | None = None
    min_score: float | None = None
    max_score: float | None = None


@dataclass(frozen=True)
class EvaluationRunPage:
    """A stable, offset-based page of evaluation runs."""

    data: tuple[EvaluationRun, ...]
    offset: int
    limit: int
    total: int


@dataclass(frozen=True)
class EvaluationResultPage:
    """A stable, offset-based page of immutable evaluation results."""

    data: tuple[EvaluationResult, ...]
    offset: int
    limit: int
    total: int
