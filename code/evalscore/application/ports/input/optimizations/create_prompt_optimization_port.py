from typing import Protocol

from evalscore.application.commands.optimizations import CreatePromptOptimizationCommand
from evalscore.domain.model.optimizations.prompt_optimization import PromptOptimization


class CreatePromptOptimizationPort(Protocol):
    async def execute(self, value: CreatePromptOptimizationCommand) -> PromptOptimization: ...
