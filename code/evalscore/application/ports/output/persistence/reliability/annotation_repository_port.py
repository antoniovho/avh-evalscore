from typing import Protocol
from uuid import UUID

from evalscore.domain.model.reliability.annotation import Annotation


class AnnotationRepositoryPort(Protocol):
    """Storage for one current human annotation per result metric."""

    async def find(self, result_id: UUID, metric_id: str) -> Annotation | None: ...

    async def save(self, annotation: Annotation) -> Annotation: ...

    async def delete(self, result_id: UUID, metric_id: str) -> bool: ...

    async def list_for_run(self, run_id: UUID) -> list[Annotation]: ...

    async def list_annotated_run_ids(self, evaluation_id: UUID) -> list[UUID]: ...
