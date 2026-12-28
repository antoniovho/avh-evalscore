from evalscore.application.ports.input.optimizations.list_prompt_optimizations_port import (
    ListPromptOptimizationsPort,
)
from evalscore.application.ports.output.persistence.optimizations.prompt_optimization_repository_port import (  # noqa: E501
    PromptOptimizationRepositoryPort,
)
from evalscore.application.queries.optimizations import (
    ListPromptOptimizationsQuery,
    PromptOptimizationPage,
)


class ListPromptOptimizationsUseCase(ListPromptOptimizationsPort):
    def __init__(self, jobs: PromptOptimizationRepositoryPort) -> None:
        self._jobs = jobs

    async def execute(self, value: ListPromptOptimizationsQuery) -> PromptOptimizationPage:
        return await self._jobs.find_page(value)
