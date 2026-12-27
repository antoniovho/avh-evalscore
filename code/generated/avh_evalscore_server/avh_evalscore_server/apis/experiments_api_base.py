# coding: utf-8

from typing import ClassVar, Dict, List, Tuple  # noqa: F401
from typing import Optional
from typing_extensions import Annotated
from pydantic import Field

from pydantic import Field
from typing import Optional
from typing_extensions import Annotated
from uuid import UUID
from avh_evalscore_server.models.create_experiment_request import CreateExperimentRequest
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.experiment import Experiment
from avh_evalscore_server.models.experiment_list_response import ExperimentListResponse
from avh_evalscore_server.models.experiment_sort_by import ExperimentSortBy
from avh_evalscore_server.models.leaderboard import Leaderboard
from avh_evalscore_server.models.sort_order import SortOrder
from avh_evalscore_server.security_api import get_token_bearerAuth

class BaseExperimentsApi:
    subclasses: ClassVar[Tuple] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        BaseExperimentsApi.subclasses = BaseExperimentsApi.subclasses + (cls,)
    async def list_experiments(
        self,
        offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")],
        limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")],
        order: Annotated[Optional[SortOrder], Field(description="Direction applied to the selected sort field.")],
        sort_by: Annotated[Optional[ExperimentSortBy], Field(description="Field used to sort experiments.")],
        evaluation_id: Annotated[Optional[Annotated[UUID, Field()]], Field(description="Return only experiments of this evaluation.")]
,
    ) -> ExperimentListResponse:
        """Returns a paginated list of experiments, optionally filtered by evaluation."""
        ...


    async def create_experiment(
        self,
        create_experiment_request: CreateExperimentRequest,
    ) -> Experiment:
        """Captures the evaluation cases and scorecard and schedules one run per variant. Returns 422 for duplicate variant names, an unknown baseline variant, an arena without a scorecard judge or an unusable prompt, and 502 when a referenced remote prompt cannot be read."""
        ...


    async def get_experiment(
        self,
        experimentId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the experiment.")]
,
    ) -> Experiment:
        """Returns an experiment with the current status of its variant runs and arena."""
        ...


    async def get_experiment_leaderboard(
        self,
        experimentId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the experiment.")]
,
    ) -> Leaderboard:
        """Ranks the variants with bootstrap confidence intervals, pass@k, cost, latency, Elo, Pareto front, paired significance against the baseline and tool confusion. Returns 409 while the experiment is RUNNING."""
        ...
