from dataclasses import dataclass
from uuid import UUID

from evalscore.domain.model.comparisons.gate_policy import GateErrorPolicy


@dataclass(frozen=True)
class SetEvaluationBaselineCommand:
    """Select a COMPLETED run of an evaluation as its baseline."""

    evaluation_id: UUID
    run_id: UUID


@dataclass(frozen=True)
class SetGatePolicyCommand:
    """Create or replace the quality gate of an evaluation."""

    evaluation_id: UUID
    min_pass_rate: float | None = None
    max_score_drop: float | None = None
    max_cost_increase: float | None = None
    required_metrics: tuple[str, ...] = ()
    error_policy: GateErrorPolicy = GateErrorPolicy.FAIL
