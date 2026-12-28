from avh_evalscore_server.apis.imported_traces_api_base import BaseImportedTracesApi
from fastapi.responses import JSONResponse

from evalscore.application.commands.traces import ScheduleTraceRunCommand, TraceCaseBinding
from evalscore.application.ports.input.traces.get_imported_trace_port import GetImportedTracePort
from evalscore.application.ports.input.traces.import_traces_port import ImportTracesPort
from evalscore.application.ports.input.traces.list_imported_traces_port import (
    ListImportedTracesPort,
)
from evalscore.application.ports.input.traces.schedule_trace_run_port import ScheduleTraceRunPort
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.queries.traces import ListImportedTracesQuery
from evalscore.bootstrap.container import get_injector
from evalscore.infrastructure.adapters.input.rest.evaluation_runs.evaluation_run_mapper import (
    EvaluationRunRestMapper,
)
from evalscore.infrastructure.adapters.input.rest.traces.imported_trace_mapper import (
    ImportedTraceRestMapper,
)


class ImportedTracesController(BaseImportedTracesApi):
    def __init__(self) -> None:
        injector = get_injector()
        self._import = injector.inject(ImportTracesPort)
        self._get = injector.inject(GetImportedTracePort)
        self._list = injector.inject(ListImportedTracesPort)
        self._schedule = injector.inject(ScheduleTraceRunPort)
        self._clock = injector.inject(ClockPort)

    async def import_traces(self, import_traces_request):
        command = ImportedTraceRestMapper.to_command(
            import_traces_request.to_dict(), self._clock.now()
        )
        traces = await self._import.execute(command)
        return {"data": [ImportedTraceRestMapper.to_trace(trace) for trace in traces]}

    async def get_imported_trace(self, traceId):  # NOSONAR
        return ImportedTraceRestMapper.to_trace(await self._get.execute(traceId))

    async def list_imported_traces(self, offset, limit, trace_id, session_id):
        page = await self._list.execute(
            ListImportedTracesQuery(offset or 0, limit or 20, trace_id, session_id)
        )
        return {
            "data": [ImportedTraceRestMapper.to_trace(trace) for trace in page.data],
            "pagination": {"offset": page.offset, "limit": page.limit, "total": page.total},
        }

    async def schedule_trace_run(self, evaluationId, schedule_trace_run_request):  # NOSONAR
        command = ScheduleTraceRunCommand(
            evaluationId,
            tuple(
                TraceCaseBinding(item.case_id, item.trace_id)
                for item in schedule_trace_run_request.bindings
            ),
        )
        run = EvaluationRunRestMapper.to_evaluation_run(await self._schedule.execute(command))
        return JSONResponse(
            status_code=202,
            content=run.model_dump(mode="json", by_alias=True),
            headers={"Location": f"/v1/evaluation-runs/{run.id}"},
        )
