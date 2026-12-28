from datetime import datetime
from typing import Protocol
from uuid import UUID

from evalscore.application.queries.optimizations import (
    ListPromptOptimizationsQuery,
    PromptOptimizationPage,
)
from evalscore.domain.model.optimizations.prompt_optimization import PromptOptimization
from evalscore.domain.model.prompts.prompt_template import PromptMessage


class PromptOptimizationRepositoryPort(Protocol):
    async def create(self, job: PromptOptimization) -> PromptOptimization: ...
    async def find_by_id(self, identifier: UUID) -> PromptOptimization | None: ...
    async def find_page(self, query: ListPromptOptimizationsQuery) -> PromptOptimizationPage: ...
    async def claim_next(self, now: datetime) -> PromptOptimization | None: ...
    async def finish(
        self,
        job: PromptOptimization,
        claimed_at: datetime,
        candidates: tuple[tuple[PromptMessage, ...], ...] = (),
    ) -> PromptOptimization:
        """Fence stale workers and atomically publish candidates with the terminal state."""
        ...
