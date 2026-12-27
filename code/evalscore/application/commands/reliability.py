from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class SetResultAnnotationCommand:
    """Replace the current human judgment of a result metric."""

    run_id: UUID
    result_id: UUID
    metric_id: str
    passed: bool | None = None
    score: float | None = None
    comment: str | None = None
