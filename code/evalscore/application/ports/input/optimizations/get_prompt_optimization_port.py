from typing import Protocol
from uuid import UUID

from evalscore.domain.model.optimizations.prompt_optimization import PromptOptimization


class GetPromptOptimizationPort(Protocol):
    async def execute(self, value: UUID) -> PromptOptimization: ...
