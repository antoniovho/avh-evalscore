from dataclasses import dataclass
from uuid import UUID

from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.optimizations.prompt_optimization import PromptOptimization


@dataclass(frozen=True)
class ListPromptOptimizationsQuery:
    offset: int = 0
    limit: int = 20
    order: SortOrder = SortOrder.DESC
    evaluation_id: UUID | None = None


@dataclass(frozen=True)
class PromptOptimizationPage:
    data: tuple[PromptOptimization, ...]
    offset: int
    limit: int
    total: int
