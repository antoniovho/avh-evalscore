from typing import Protocol
from uuid import UUID

from evalscore.domain.model.reliability.annotation import Annotation


class GetResultAnnotationPort(Protocol):
    """GetResultAnnotation application boundary."""

    async def execute(self, run_id: UUID, result_id: UUID, metric_id: str) -> Annotation: ...
