"""Adapt the annotation persistence port to PostgreSQL."""

from uuid import UUID

from evalscore.application.ports.output.persistence.reliability.annotation_repository_port import (
    AnnotationRepositoryPort,
)
from evalscore.domain.model.reliability.annotation import Annotation
from evalscore.infrastructure.adapters.output.reliability.persistence.mappers.annotation_persistence_mapper import (  # noqa: E501
    from_record,
    to_record,
)
from evalscore.infrastructure.adapters.output.reliability.persistence.repositories.annotation_repository import (  # noqa: E501
    AnnotationRepository,
)


class AnnotationPersistenceAdapter(AnnotationRepositoryPort):
    def __init__(self, repository: AnnotationRepository) -> None:
        self._repository = repository

    async def find(self, result_id: UUID, metric_id: str) -> Annotation | None:
        record = await self._repository.find(result_id, metric_id)
        return from_record(record) if record is not None else None

    async def save(self, annotation: Annotation) -> Annotation:
        return from_record(await self._repository.upsert(to_record(annotation)))

    async def delete(self, result_id: UUID, metric_id: str) -> bool:
        return await self._repository.delete(result_id, metric_id)

    async def list_for_run(self, run_id: UUID) -> list[Annotation]:
        return [from_record(record) for record in await self._repository.list_for_run(run_id)]

    async def list_annotated_run_ids(self, evaluation_id: UUID) -> list[UUID]:
        return await self._repository.list_annotated_run_ids(evaluation_id)
