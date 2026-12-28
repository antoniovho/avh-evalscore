from typing import Protocol

from evalscore.domain.model.optimizations.prompt_optimization import PromptOptimization
from evalscore.domain.model.prompts.prompt_template import PromptMessage


class PromptOptimizerPort(Protocol):
    async def optimize(self, job: PromptOptimization) -> tuple[tuple[PromptMessage, ...], ...]:
        """Propose bounded candidates using the pinned target and scorecard judge."""
        ...
