"""Implement generated optimization operations through application ports."""

from avh_evalscore_server.apis.prompt_optimizations_api_base import BasePromptOptimizationsApi
from fastapi.responses import JSONResponse

from evalscore.application.ports.input.optimizations.create_optimization_experiment_port import (
    CreateOptimizationExperimentPort,
)
from evalscore.application.ports.input.optimizations.create_prompt_optimization_port import (
    CreatePromptOptimizationPort,
)
from evalscore.application.ports.input.optimizations.get_prompt_optimization_port import (
    GetPromptOptimizationPort,
)
from evalscore.application.ports.input.optimizations.list_prompt_optimizations_port import (
    ListPromptOptimizationsPort,
)
from evalscore.bootstrap.container import get_injector
from evalscore.infrastructure.adapters.input.rest.experiments.experiment_mapper import (
    ExperimentRestMapper,
)
from evalscore.infrastructure.adapters.input.rest.optimizations.prompt_optimization_mapper import (
    PromptOptimizationRestMapper,
)


class PromptOptimizationsController(BasePromptOptimizationsApi):
    def __init__(self) -> None:
        injector = get_injector()
        self._create = injector.inject(CreatePromptOptimizationPort)
        self._get = injector.inject(GetPromptOptimizationPort)
        self._list = injector.inject(ListPromptOptimizationsPort)
        self._experiment = injector.inject(CreateOptimizationExperimentPort)

    async def create_prompt_optimization(self, create_prompt_optimization_request):
        command = PromptOptimizationRestMapper.to_create_command(create_prompt_optimization_request)
        job = PromptOptimizationRestMapper.to_job(await self._create.execute(command))
        return JSONResponse(
            status_code=202,
            content=job.model_dump(mode="json", by_alias=True),
            headers={"Location": f"/v1/prompt-optimizations/{job.id}"},
        )

    async def get_prompt_optimization(self, optimizationId):  # NOSONAR
        return PromptOptimizationRestMapper.to_job(await self._get.execute(optimizationId))

    async def list_prompt_optimizations(self, offset, limit, order, evaluation_id):
        query = PromptOptimizationRestMapper.to_query(offset, limit, order, evaluation_id)
        return PromptOptimizationRestMapper.to_page(await self._list.execute(query))

    async def create_optimization_experiment(
        self,
        optimizationId,  # NOSONAR
        create_optimization_experiment_request,
    ):
        command = PromptOptimizationRestMapper.to_experiment_command(
            optimizationId, create_optimization_experiment_request
        )
        experiment = ExperimentRestMapper.to_experiment(await self._experiment.execute(command))
        return JSONResponse(
            status_code=202,
            content=experiment.model_dump(mode="json", by_alias=True),
            headers={"Location": f"/v1/experiments/{experiment.id}"},
        )
