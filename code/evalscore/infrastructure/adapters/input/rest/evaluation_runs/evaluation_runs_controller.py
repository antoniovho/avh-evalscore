"""Controller implementing the generated asynchronous evaluation-runs API."""

from uuid import UUID

from avh_evalscore_server.apis.evaluation_runs_api_base import BaseEvaluationRunsApi

from evalscore.application.ports.input.evaluation_runs.cancel_evaluation_run_port import (
    CancelEvaluationRunPort,
)
from evalscore.application.ports.input.evaluation_runs.get_evaluation_result_trace_port import (
    GetEvaluationResultTracePort,
)
from evalscore.application.ports.input.evaluation_runs.get_evaluation_run_port import (
    GetEvaluationRunPort,
)
from evalscore.application.ports.input.evaluation_runs.list_evaluation_case_runs_port import (
    ListEvaluationCaseRunsPort,
)
from evalscore.application.ports.input.evaluation_runs.list_evaluation_run_results_port import (
    ListEvaluationRunResultsPort,
)
from evalscore.application.ports.input.evaluation_runs.list_evaluation_runs_port import (
    ListEvaluationRunsPort,
)
from evalscore.application.ports.input.evaluation_runs.schedule_evaluation_case_run_port import (
    ScheduleEvaluationCaseRunPort,
)
from evalscore.application.ports.input.evaluation_runs.schedule_evaluation_run_port import (
    ScheduleEvaluationRunPort,
)
from evalscore.bootstrap.container import get_injector
from evalscore.infrastructure.adapters.input.rest.evaluation_runs.evaluation_run_mapper import (
    EvaluationRunRestMapper,
)


class EvaluationRunsController(BaseEvaluationRunsApi):
    """Delegate generated run endpoints to scheduling and read-model use cases."""

    def __init__(self) -> None:
        injector = get_injector()
        self._list_case_runs = injector.inject(ListEvaluationCaseRunsPort)
        self._schedule_case_run = injector.inject(ScheduleEvaluationCaseRunPort)
        self._list_runs = injector.inject(ListEvaluationRunsPort)
        self._schedule_run = injector.inject(ScheduleEvaluationRunPort)
        self._get_run = injector.inject(GetEvaluationRunPort)
        self._list_results = injector.inject(ListEvaluationRunResultsPort)
        self._get_result_trace = injector.inject(GetEvaluationResultTracePort)
        self._cancel_run = injector.inject(CancelEvaluationRunPort)

    async def list_evaluation_case_runs(
        self,
        evaluationId,  # NOSONAR
        caseId,  # NOSONAR
        offset,
        limit,
        order,
        sort_by,
        status,
    ):
        query = EvaluationRunRestMapper.to_list_evaluation_case_runs_query(
            evaluationId, caseId, offset, limit, order, sort_by, status
        )
        page = await self._list_case_runs.execute(query)
        return EvaluationRunRestMapper.to_evaluation_run_page(page)

    async def schedule_evaluation_case_run(
        self,
        evaluationId: UUID,  # NOSONAR
        caseId: UUID,  # NOSONAR
    ):
        return EvaluationRunRestMapper.to_evaluation_run(
            await self._schedule_case_run.execute(evaluationId, caseId)
        )

    async def list_evaluation_runs(
        self,
        evaluationId,  # NOSONAR
        offset,
        limit,
        order,
        sort_by,
        status,
    ):
        query = EvaluationRunRestMapper.to_list_evaluation_runs_query(
            evaluationId, offset, limit, order, sort_by, status
        )
        page = await self._list_runs.execute(query)
        return EvaluationRunRestMapper.to_evaluation_run_page(page)

    async def schedule_evaluation_run(
        self,
        evaluationId: UUID,  # NOSONAR
        schedule_evaluation_run_request=None,
    ):
        reference = EvaluationRunRestMapper.to_prompt_override(schedule_evaluation_run_request)
        if reference is None:
            evaluation_run = await self._schedule_run.execute(evaluationId)
        else:
            evaluation_run = await self._schedule_run.execute(evaluationId, reference)
        return EvaluationRunRestMapper.to_evaluation_run(evaluation_run)

    async def get_evaluation_run(
        self,
        runId: UUID,  # NOSONAR
    ):
        return EvaluationRunRestMapper.to_evaluation_run(await self._get_run.execute(runId))

    async def list_evaluation_run_results(
        self,
        runId,  # NOSONAR
        offset,
        limit,
        order,
        sort_by,
        passed,
        status,
        case_id,
        min_score,
        max_score,
    ):
        query = EvaluationRunRestMapper.to_list_evaluation_run_results_query(
            runId, offset, limit, order, sort_by, passed, status, case_id, min_score, max_score
        )
        page = await self._list_results.execute(query)
        return EvaluationRunRestMapper.to_evaluation_result_page(page)

    async def get_evaluation_run_result_trace(
        self,
        runId: UUID,  # NOSONAR
        resultId: UUID,  # NOSONAR
    ):
        result = await self._get_result_trace.execute(runId, resultId)
        return EvaluationRunRestMapper.to_evaluation_result_trace(result)

    async def cancel_evaluation_run(
        self,
        runId: UUID,  # NOSONAR
    ):
        return EvaluationRunRestMapper.to_evaluation_run(await self._cancel_run.execute(runId))
