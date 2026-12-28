# coding: utf-8

from typing import ClassVar, Dict, List, Tuple  # noqa: F401
from typing import Optional
from typing_extensions import Annotated
from pydantic import Field

from pydantic import Field
from typing import Optional
from typing_extensions import Annotated
from uuid import UUID
from avh_evalscore_server.models.create_optimization_experiment_request import CreateOptimizationExperimentRequest
from avh_evalscore_server.models.create_prompt_optimization_request import CreatePromptOptimizationRequest
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.experiment import Experiment
from avh_evalscore_server.models.prompt_optimization import PromptOptimization
from avh_evalscore_server.models.prompt_optimization_list_response import PromptOptimizationListResponse
from avh_evalscore_server.models.sort_order import SortOrder
from avh_evalscore_server.security_api import get_token_bearerAuth

class BasePromptOptimizationsApi:
    subclasses: ClassVar[Tuple] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        BasePromptOptimizationsApi.subclasses = BasePromptOptimizationsApi.subclasses + (cls,)
    async def list_prompt_optimizations(
        self,
        offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")],
        limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")],
        order: Annotated[Optional[SortOrder], Field(description="Direction applied to the selected sort field.")],
        evaluation_id: Annotated[Optional[Annotated[UUID, Field()]], Field(description="Filter by evaluation UUID.")]
,
    ) -> PromptOptimizationListResponse:
        """Returns jobs ordered by creation time and UUID, with offset pagination."""
        ...


    async def create_prompt_optimization(
        self,
        create_prompt_optimization_request: CreatePromptOptimizationRequest,
    ) -> PromptOptimization:
        """Queues GEPA using immutable snapshots from a COMPLETED run with a LOCAL prompt and a scorecard judge. At least two distinct cases must have a failed selected metric without metric errors. ERROR-only cases are excluded. Selected metric IDs must exist in the source scorecard. No provider calls occur during the HTTP request. The job has a 30-minute deadline. Candidates preserve template variables and are atomically stored as versions of a new LOCAL prompt with OPTIMIZER origin; existing prompts and evaluations are unchanged. GEPA may retain the base prompt, reported by changedFromBase&#x3D;false. A failed job publishes no candidates. Credentials and provider error bodies are never exposed. Returns 422 for incompatible source evidence."""
        ...


    async def get_prompt_optimization(
        self,
        optimizationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt optimization.")]
,
    ) -> PromptOptimization:
        """Get prompt optimization"""
        ...


    async def create_optimization_experiment(
        self,
        optimizationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt optimization.")]
,
        create_optimization_experiment_request: CreateOptimizationExperimentRequest,
    ) -> Experiment:
        """Schedules a new experiment from a COMPLETED optimization, using the original full case and evaluation snapshots. The baseline uses the original pinned prompt; each candidate uses an OPTIMIZER version. Current evaluation edits do not affect the experiment. Repeated requests create separate experiments. Returns 422 unless the job completed with candidates."""
        ...
