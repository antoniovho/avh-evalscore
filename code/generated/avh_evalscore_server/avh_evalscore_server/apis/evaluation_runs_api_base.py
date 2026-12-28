# coding: utf-8

from typing import ClassVar, Dict, List, Tuple  # noqa: F401
from typing import Optional
from typing_extensions import Annotated
from pydantic import Field

from pydantic import Field
from typing import Optional, Union
from typing_extensions import Annotated
from uuid import UUID
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.evaluation_result_list_response import EvaluationResultListResponse
from avh_evalscore_server.models.evaluation_result_sort_by import EvaluationResultSortBy
from avh_evalscore_server.models.evaluation_result_status import EvaluationResultStatus
from avh_evalscore_server.models.evaluation_result_trace import EvaluationResultTrace
from avh_evalscore_server.models.evaluation_run import EvaluationRun
from avh_evalscore_server.models.evaluation_run_list_response import EvaluationRunListResponse
from avh_evalscore_server.models.evaluation_run_sort_by import EvaluationRunSortBy
from avh_evalscore_server.models.evaluation_run_status import EvaluationRunStatus
from avh_evalscore_server.models.schedule_evaluation_run_request import ScheduleEvaluationRunRequest
from avh_evalscore_server.models.sort_order import SortOrder
from avh_evalscore_server.security_api import get_token_bearerAuth

class BaseEvaluationRunsApi:
    subclasses: ClassVar[Tuple] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        BaseEvaluationRunsApi.subclasses = BaseEvaluationRunsApi.subclasses + (cls,)
    async def list_evaluation_case_runs(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
,
        caseId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation case.")]
,
        offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")],
        limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")],
        order: Annotated[Optional[SortOrder], Field(description="Direction applied to the selected sort field.")],
        sort_by: Annotated[Optional[EvaluationRunSortBy], Field(description="Field used to order evaluation runs.")],
        status: Annotated[Optional[EvaluationRunStatus], Field(description="Return only runs in this lifecycle state.")],
    ) -> EvaluationRunListResponse:
        """Returns a paginated history of runs whose immutable snapshot contains the case."""
        ...


    async def schedule_evaluation_case_run(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
,
        caseId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation case.")]
,
    ) -> EvaluationRun:
        """Captures the current evaluation configuration and the requested owned case, then schedules its asynchronous execution. The resulting run contains a single immutable case snapshot."""
        ...


    async def list_evaluation_runs(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
,
        offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")],
        limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")],
        order: Annotated[Optional[SortOrder], Field(description="Direction applied to the selected sort field.")],
        sort_by: Annotated[Optional[EvaluationRunSortBy], Field(description="Field used to order evaluation runs.")],
        status: Annotated[Optional[EvaluationRunStatus], Field(description="Return only runs in this lifecycle state.")],
    ) -> EvaluationRunListResponse:
        """Returns a paginated list of historical and active runs for an evaluation."""
        ...


    async def schedule_evaluation_run(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
,
        schedule_evaluation_run_request: Optional[ScheduleEvaluationRunRequest],
    ) -> EvaluationRun:
        """Captures the current evaluation definition and schedules it for asynchronous processing. An optional promptRef overrides the prompt only in this run&#39;s snapshot and is resolved and pinned before scheduling. The evaluation is never modified. The override requires a LITELLM target (422 otherwise); unknown LOCAL prompts/versions or missing template variables return 422 and provider failures return 502. Without an override, existing bodyless scheduling is unchanged."""
        ...


    async def get_evaluation_run(
        self,
        runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
,
    ) -> EvaluationRun:
        """Returns the status, immutable configuration snapshot, and failure detail of one run."""
        ...


    async def list_evaluation_run_results(
        self,
        runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
,
        offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")],
        limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")],
        order: Annotated[Optional[SortOrder], Field(description="Direction applied to the selected sort field.")],
        sort_by: Annotated[Optional[EvaluationResultSortBy], Field(description="Field used to order evaluation results.")],
        passed: Annotated[Optional[bool], Field(description="Return attempts where all metrics and trajectory constraints passed or failed.")],
        status: Annotated[Optional[EvaluationResultStatus], Field(description="Return only result attempts with this outcome.")],
        case_id: Annotated[Optional[Annotated[UUID, Field()]], Field(description="Return only result attempts for this evaluation case.")]
,
        min_score: Annotated[Optional[Annotated[float, Field(le=1, ge=0)]], Field(description="Inclusive lower bound for the informational weighted aggregate score.")],
        max_score: Annotated[Optional[Annotated[float, Field(le=1, ge=0)]], Field(description="Inclusive upper bound for the informational weighted aggregate score.")],
    ) -> EvaluationResultListResponse:
        """Returns a paginated list of result attempts produced by the requested run."""
        ...


    async def get_evaluation_run_result_trace(
        self,
        runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
,
        resultId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation result attempt.")]
,
    ) -> EvaluationResultTrace:
        """Returns the complete persisted output, target trace, and judge traces produced for each metric of one result attempt. Listings only return previews of this content."""
        ...


    async def cancel_evaluation_run(
        self,
        runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
,
    ) -> EvaluationRun:
        """Requests cancellation of a run that has not reached a terminal state."""
        ...
