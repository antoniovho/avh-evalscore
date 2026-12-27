"""One replaceable human judgment for a result metric."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from evalscore.domain.model.exceptions.validation_error import ValidationError


@dataclass(frozen=True)
class Annotation:
    """Explicit labels inform agreement; scores inform rank correlation."""

    result_id: UUID
    metric_id: str
    updated_at: datetime
    passed: bool | None = None
    score: float | None = None
    comment: str | None = None

    def __post_init__(self) -> None:
        if self.passed is None and self.score is None:
            raise ValidationError("an annotation requires a pass/fail label or a score")
        if self.score is not None and not 0 <= self.score <= 1:
            raise ValidationError("annotation score must be between zero and one")
        if self.comment is not None and len(self.comment) > 4000:
            raise ValidationError("annotation comment cannot exceed 4000 characters")
