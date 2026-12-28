from typing import Protocol

from evalscore.domain.model.optimizations.prompt_optimization import PromptOptimization


class ProcessNextPromptOptimizationPort(Protocol):
    async def execute(self, value: None = None) -> PromptOptimization | None: ...
