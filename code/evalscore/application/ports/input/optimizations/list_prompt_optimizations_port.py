from typing import Protocol

from evalscore.application.queries.optimizations import (
    ListPromptOptimizationsQuery,
    PromptOptimizationPage,
)


class ListPromptOptimizationsPort(Protocol):
    async def execute(self, value: ListPromptOptimizationsQuery) -> PromptOptimizationPage: ...
