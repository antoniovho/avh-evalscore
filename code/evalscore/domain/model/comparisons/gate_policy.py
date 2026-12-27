"""Quality gate stored for an evaluation."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.exceptions.validation_error import ValidationError

MAX_REQUIRED_METRICS = 50
MAX_COST_INCREASE_LIMIT = 100.0


class GateErrorPolicy(StrEnum):
    """How ERROR attempts are treated: counted as failures or ignored."""

    FAIL = "FAIL"
    EXCLUDE = "EXCLUDE"


@dataclass(frozen=True)
class GatePolicy:
    """Thresholds a run must satisfy; relative rules use the evaluation baseline."""

    evaluation_id: UUID
    min_pass_rate: float | None
    max_score_drop: float | None
    max_cost_increase: float | None
    required_metrics: tuple[str, ...]
    error_policy: GateErrorPolicy
    updated_at: datetime

    def __post_init__(self) -> None:
        if (
            self.min_pass_rate is None
            and self.max_score_drop is None
            and self.max_cost_increase is None
            and not self.required_metrics
        ):
            raise ValidationError("a gate policy requires at least one rule")
        _require_between("minPassRate", self.min_pass_rate, 1.0)
        _require_between("maxScoreDrop", self.max_score_drop, 1.0)
        _require_between("maxCostIncrease", self.max_cost_increase, MAX_COST_INCREASE_LIMIT)
        if len(self.required_metrics) > MAX_REQUIRED_METRICS:
            raise ValidationError(
                f"a gate policy accepts at most {MAX_REQUIRED_METRICS} required metrics"
            )
        if len(set(self.required_metrics)) != len(self.required_metrics):
            raise ValidationError("gate policy required metrics must be unique")


def _require_between(name: str, value: float | None, upper: float) -> None:
    if value is not None and not 0 <= value <= upper:
        raise ValidationError(f"gate policy {name} must be between 0 and {upper:g}")
