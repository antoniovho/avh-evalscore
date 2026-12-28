from uuid import UUID

from evalscore.application.ports.input.optimizations.get_prompt_optimization_port import (
    GetPromptOptimizationPort,
)
from evalscore.application.ports.output.persistence.optimizations.prompt_optimization_repository_port import (  # noqa: E501
    PromptOptimizationRepositoryPort,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.optimizations.prompt_optimization import PromptOptimization


class GetPromptOptimizationUseCase(GetPromptOptimizationPort):
    def __init__(self, jobs: PromptOptimizationRepositoryPort) -> None:
        self._jobs = jobs

    async def execute(self, value: UUID) -> PromptOptimization:
        job = await self._jobs.find_by_id(value)
        if job is None:
            raise EntityNotFoundError("prompt optimization", str(value))
        return job
