from dataclasses import dataclass, field
from uuid import UUID

from evalscore.domain.model.optimizations.prompt_optimization import OptimizationSettings


@dataclass(frozen=True)
class CreatePromptOptimizationCommand:
    source_run_id: UUID
    metric_ids: tuple[str, ...] | None = None
    settings: OptimizationSettings = field(default_factory=OptimizationSettings)


@dataclass(frozen=True)
class CreateOptimizationExperimentCommand:
    optimization_id: UUID
    name: str
    repetitions: int = 1
