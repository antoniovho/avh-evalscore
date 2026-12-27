"""Reference run that comparisons and gates of an evaluation are measured against."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class EvaluationBaseline:
    """The COMPLETED run an evaluation uses as its reference."""

    evaluation_id: UUID
    run_id: UUID
    updated_at: datetime
