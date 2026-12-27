from dataclasses import dataclass
from uuid import UUID

from evalscore.domain.model.evaluations.evaluation import TargetConfiguration


@dataclass(frozen=True)
class ExperimentVariantCommand:
    """One named target configuration to evaluate within an experiment."""

    name: str
    target: TargetConfiguration


@dataclass(frozen=True)
class CreateExperimentCommand:
    """Run one evaluation against several target variants and rank them.

    ``repetitions`` defaults to the evaluation repetitions when ``None``; an arena is
    requested when ``arena_criteria`` is set.
    """

    name: str
    description: str | None
    evaluation_id: UUID
    variants: tuple[ExperimentVariantCommand, ...]
    baseline_variant: str
    repetitions: int | None = None
    arena_criteria: str | None = None
