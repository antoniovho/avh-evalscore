# coding: utf-8

from typing import ClassVar, Dict, List, Tuple  # noqa: F401
from typing import Optional
from typing_extensions import Annotated
from pydantic import Field

from pydantic import Field
from typing import Optional
from typing_extensions import Annotated
from uuid import UUID
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.evaluation_run import EvaluationRun
from avh_evalscore_server.models.import_traces_request import ImportTracesRequest
from avh_evalscore_server.models.import_traces_response import ImportTracesResponse
from avh_evalscore_server.models.imported_trace import ImportedTrace
from avh_evalscore_server.models.imported_trace_list_response import ImportedTraceListResponse
from avh_evalscore_server.models.schedule_trace_run_request import ScheduleTraceRunRequest
from avh_evalscore_server.security_api import get_token_bearerAuth, get_token_ingestionKey

class BaseImportedTracesApi:
    subclasses: ClassVar[Tuple] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        BaseImportedTracesApi.subclasses = BaseImportedTracesApi.subclasses + (cls,)
    async def list_imported_traces(
        self,
        offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")],
        limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")],
        trace_id: Annotated[Optional[Annotated[str, Field(strict=True, max_length=255)]], Field(description="")]
,
        session_id: Annotated[Optional[Annotated[str, Field(strict=True, max_length=255)]], Field(description="")]
,
    ) -> ImportedTraceListResponse:
        """Lists imported snapshots ordered by creation time and UUID descending."""
        ...


    async def import_traces(
        self,
        import_traces_request: ImportTracesRequest,
    ) -> ImportTracesResponse:
        """Atomically imports a normalized trace or a LiteLLM generic_api batch. Events are grouped within the request by trace_id, falling back to session_id and then id. Groups are immutable; later batches create separate snapshots retrievable by traceId/sessionId. Identical normalized evidence is deduplicated. Different content creates a new snapshot. Accepts chat completion events only, with a maximum body size of 5 MiB. Never invokes a provider. Unknown provider metadata and credentials are discarded."""
        ...


    async def get_imported_trace(
        self,
        traceId: Annotated[Annotated[UUID, Field()], Field(description="")]
,
    ) -> ImportedTrace:
        """Returns complete imported evidence."""
        ...


    async def schedule_trace_run(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="")]
,
        schedule_trace_run_request: ScheduleTraceRunRequest,
    ) -> EvaluationRun:
        """Pins selected cases and imported evidence with the current scorecard. Each case must belong to this evaluation and appear once. Runs exactly one attempt per binding regardless of evaluation repetitions. Uses existing run lifecycle, results and cancellation. Never checks or invokes the target or resolves its prompt; judge access remains necessary for judge-based metrics. Failed external executions and empty final textual responses produce ERROR results with evidence retained. Returns 404 for missing cases or traces and 422 for invalid bindings."""
        ...
