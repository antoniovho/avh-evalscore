from typing import Protocol
from uuid import UUID


class DeleteResultAnnotationPort(Protocol):
    """DeleteResultAnnotation application boundary."""

    async def execute(self, run_id: UUID, result_id: UUID, metric_id: str) -> None: ...
