"""Application persistence adapter for Evaluation aggregates."""

from uuid import UUID

from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.queries.evaluations import (
    EvaluationCasePage,
    EvaluationPage,
    ListEvaluationCasesQuery,
    ListEvaluationsQuery,
)
from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.infrastructure.adapters.output.evaluations.persistence.mappers.evaluation_persistence_mapper import (  # noqa: E501
    case_from_record,
    case_to_record,
    evaluation_from_record,
    evaluation_to_record,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.repositories.evaluation_repository import (  # noqa: E501
    EvaluationRepository,
)


class EvaluationPersistenceAdapter(EvaluationRepositoryPort):
    """Adapt the Evaluation persistence port to its PostgreSQL repository."""

    def __init__(self, repository: EvaluationRepository) -> None:
        self._repository = repository

    async def save(self, evaluation: Evaluation) -> Evaluation:
        record = await self._repository.save(evaluation_to_record(evaluation))
        return evaluation_from_record(record)

    async def find_by_id(self, identifier: UUID) -> Evaluation | None:
        record = await self._repository.find_by_id(identifier)
        return evaluation_from_record(record) if record is not None else None

    async def find_page(self, query: ListEvaluationsQuery) -> EvaluationPage:
        records, total = await self._repository.find_page(query)
        return EvaluationPage(
            data=tuple(evaluation_from_record(record) for record in records),
            offset=query.offset,
            limit=query.limit,
            total=total,
        )

    async def save_case(self, evaluation_case: EvaluationCase) -> EvaluationCase:
        record = await self._repository.save_case(case_to_record(evaluation_case))
        return case_from_record(record)

    async def save_cases(self, evaluation_cases: list[EvaluationCase]) -> list[EvaluationCase]:
        records = await self._repository.save_cases(
            [case_to_record(evaluation_case) for evaluation_case in evaluation_cases]
        )
        return [case_from_record(record) for record in records]

    async def list_cases(self, evaluation_id: UUID) -> list[EvaluationCase]:
        records = await self._repository.list_cases(evaluation_id)
        return [case_from_record(record) for record in records]

    async def find_case_by_id(self, evaluation_id: UUID, case_id: UUID) -> EvaluationCase | None:
        record = await self._repository.find_case_by_id(evaluation_id, case_id)
        return case_from_record(record) if record is not None else None

    async def find_cases_page(self, query: ListEvaluationCasesQuery) -> EvaluationCasePage:
        records, total = await self._repository.find_cases_page(query)
        return EvaluationCasePage(
            data=tuple(case_from_record(record) for record in records),
            offset=query.offset,
            limit=query.limit,
            total=total,
        )
