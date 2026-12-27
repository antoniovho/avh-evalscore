from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class CompareEvaluationRunQuery:
    """Compare a run with ``baseline_run_id``, or with the evaluation baseline when ``None``."""

    run_id: UUID
    baseline_run_id: UUID | None = None
