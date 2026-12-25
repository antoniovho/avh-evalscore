"""Controller implementing the generated evaluation-definition API."""

from uuid import UUID

from avh_evalscore_server.apis.evaluations_api_base import BaseEvaluationsApi
from avh_evalscore_server.models.create_evaluation_case_request import CreateEvaluationCaseRequest
from avh_evalscore_server.models.create_evaluation_request import CreateEvaluationRequest
from avh_evalscore_server.models.evaluation_case_import_response import (
    EvaluationCaseImportResponse,
)
from avh_evalscore_server.models.update_evaluation_request import UpdateEvaluationRequest

from evalscore.application.commands.evaluations import ImportEvaluationCasesCommand
from evalscore.application.ports.input.evaluations.create_evaluation_case_port import (
    CreateEvaluationCasePort,
)
from evalscore.application.ports.input.evaluations.create_evaluation_port import (
    CreateEvaluationPort,
)
from evalscore.application.ports.input.evaluations.export_evaluation_cases_port import (
    ExportEvaluationCasesPort,
)
from evalscore.application.ports.input.evaluations.get_evaluation_case_port import (
    GetEvaluationCasePort,
)
from evalscore.application.ports.input.evaluations.get_evaluation_port import GetEvaluationPort
from evalscore.application.ports.input.evaluations.import_evaluation_cases_port import (
    ImportEvaluationCasesPort,
)
from evalscore.application.ports.input.evaluations.list_evaluation_cases_port import (
    ListEvaluationCasesPort,
)
from evalscore.application.ports.input.evaluations.list_evaluations_port import ListEvaluationsPort
from evalscore.application.ports.input.evaluations.update_evaluation_case_port import (
    UpdateEvaluationCasePort,
)
from evalscore.application.ports.input.evaluations.update_evaluation_port import (
    UpdateEvaluationPort,
)
from evalscore.bootstrap.container import get_injector
from evalscore.infrastructure.adapters.input.rest.evaluations.case_jsonl import (
    parse_case_import,
    serialize_cases,
)
from evalscore.infrastructure.adapters.input.rest.evaluations.evaluation_mapper import (
    EvaluationRestMapper,
)


class EvaluationsController(BaseEvaluationsApi):
    """Delegate generated endpoints to the evaluation authoring use cases."""

    def __init__(self) -> None:
        injector = get_injector()
        self._create = injector.inject(CreateEvaluationPort)
        self._get = injector.inject(GetEvaluationPort)
        self._list = injector.inject(ListEvaluationsPort)
        self._update = injector.inject(UpdateEvaluationPort)
        self._create_case = injector.inject(CreateEvaluationCasePort)
        self._get_case = injector.inject(GetEvaluationCasePort)
        self._list_cases = injector.inject(ListEvaluationCasesPort)
        self._update_case = injector.inject(UpdateEvaluationCasePort)
        self._import_cases = injector.inject(ImportEvaluationCasesPort)
        self._export_cases = injector.inject(ExportEvaluationCasesPort)

    async def list_evaluations(self, offset, limit, order, sort_by, name, target_kind):
        query = EvaluationRestMapper.to_list_evaluations_query(
            offset, limit, order, sort_by, name, target_kind
        )
        page = await self._list.execute(query)
        return EvaluationRestMapper.to_evaluation_page(page)

    async def create_evaluation(self, create_evaluation_request: CreateEvaluationRequest):
        command = EvaluationRestMapper.to_create_evaluation_command(create_evaluation_request)
        evaluation = await self._create.execute(command)
        return EvaluationRestMapper.to_evaluation(evaluation)

    async def get_evaluation(self, evaluationId: UUID):  # NOSONAR
        return EvaluationRestMapper.to_evaluation(await self._get.execute(evaluationId))

    async def update_evaluation(
        self,
        evaluationId: UUID,  # NOSONAR
        update_evaluation_request: UpdateEvaluationRequest,
    ):
        current = await self._get.execute(evaluationId)
        command = EvaluationRestMapper.to_update_evaluation_command(
            current, update_evaluation_request
        )
        evaluation = await self._update.execute(evaluationId, command)
        return EvaluationRestMapper.to_evaluation(evaluation)

    async def list_evaluation_cases(
        self,
        evaluationId,  # NOSONAR
        offset,
        limit,
        order,
        sort_by,
        kind,
    ):
        query = EvaluationRestMapper.to_list_evaluation_cases_query(
            evaluationId, offset, limit, order, sort_by, kind
        )
        page = await self._list_cases.execute(query)
        return EvaluationRestMapper.to_evaluation_case_page(page)

    async def create_evaluation_case(
        self,
        evaluationId: UUID,  # NOSONAR
        create_evaluation_case_request: CreateEvaluationCaseRequest,
    ):
        command = EvaluationRestMapper.to_create_case_command(
            evaluationId, create_evaluation_case_request
        )
        evaluation_case = await self._create_case.execute(command)
        return EvaluationRestMapper.to_evaluation_case(evaluation_case)

    async def get_evaluation_case(
        self,
        evaluationId: UUID,  # NOSONAR
        caseId: UUID,  # NOSONAR
    ):
        return EvaluationRestMapper.to_evaluation_case(
            await self._get_case.execute(evaluationId, caseId)
        )

    async def update_evaluation_case(
        self,
        evaluationId: UUID,  # NOSONAR
        caseId: UUID,  # NOSONAR
        create_evaluation_case_request: CreateEvaluationCaseRequest,
    ):
        command = EvaluationRestMapper.to_update_case_command(create_evaluation_case_request)
        evaluation_case = await self._update_case.execute(evaluationId, caseId, command)
        return EvaluationRestMapper.to_evaluation_case(evaluation_case)

    async def import_evaluation_cases(
        self,
        evaluationId: UUID,  # NOSONAR
        body: bytes,
    ) -> EvaluationCaseImportResponse:
        await self._get.execute(evaluationId)
        records = parse_case_import(body)
        created = await self._import_cases.execute(
            ImportEvaluationCasesCommand(evaluation_id=evaluationId, records=records)
        )
        return EvaluationCaseImportResponse(importedCount=len(created))

    async def export_evaluation_cases(self, evaluationId: UUID) -> bytes:  # NOSONAR
        cases = await self._export_cases.execute(evaluationId)
        document = serialize_cases(
            EvaluationRestMapper.to_case_export_record(case) for case in cases
        )
        return document.encode("utf-8")
