"""Experiments run one evaluation against several target variants and rank them."""

import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation import TargetConfiguration
from evalscore.domain.model.exceptions.validation_error import ValidationError

MIN_VARIANTS = 2
MAX_VARIANTS = 10
MAX_EXPERIMENT_REPETITIONS = 10
MAX_EXPERIMENT_NAME_LENGTH = 255
MAX_EXPERIMENT_TEXT_LENGTH = 5000
MAX_VARIANT_NAME_LENGTH = 100
_VARIANT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_PENDING_RUN_STATUSES = frozenset({EvaluationRunStatus.CREATED, EvaluationRunStatus.RUNNING})


class ExperimentStatus(StrEnum):
    """Lifecycle derived from the variant runs and the optional arena."""

    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ArenaStatus(StrEnum):
    """Lifecycle of the pairwise judge comparison of an experiment."""

    NOT_REQUESTED = "NOT_REQUESTED"
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


_ACTIVE_ARENA_STATUSES = frozenset({ArenaStatus.PENDING, ArenaStatus.RUNNING})


@dataclass(frozen=True)
class ExperimentVariant:
    """One named target configuration and the run that evaluates it."""

    name: str
    target: TargetConfiguration
    run_id: UUID
    run_status: EvaluationRunStatus

    def __post_init__(self) -> None:
        if len(self.name) > MAX_VARIANT_NAME_LENGTH or not _VARIANT_NAME.fullmatch(self.name):
            raise ValidationError(
                "variant names must start with a letter or digit, use only letters, digits, "
                f"'_', '.' or '-', and have at most {MAX_VARIANT_NAME_LENGTH} characters"
            )

    @property
    def finished(self) -> bool:
        """Return whether the variant run reached a terminal state."""
        return self.run_status not in _PENDING_RUN_STATUSES


@dataclass(frozen=True)
class ArenaMatch:
    """The judge's preferred variant among the outputs produced for one case."""

    case_id: UUID
    contestants: tuple[str, ...]
    winner: str

    def __post_init__(self) -> None:
        if len(set(self.contestants)) < MIN_VARIANTS or self.winner not in self.contestants:
            raise ValidationError(
                "an arena match needs two distinct contestants and one of them as winner"
            )


@dataclass
class Experiment:
    """Aggregate root comparing variants of one evaluation under identical cases."""

    identifier: UUID
    name: str
    description: str | None
    evaluation_id: UUID
    variants: tuple[ExperimentVariant, ...]
    baseline_variant: str
    repetitions: int
    created_at: datetime
    updated_at: datetime
    arena_criteria: str | None = None
    arena_status: ArenaStatus = ArenaStatus.NOT_REQUESTED
    arena_error: str | None = None
    arena_matches: tuple[ArenaMatch, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        self._validate()

    @property
    def status(self) -> ExperimentStatus:
        """Derive the status: running while work is pending, failed if any part failed."""
        if (
            any(not variant.finished for variant in self.variants)
            or self.arena_status in _ACTIVE_ARENA_STATUSES
        ):
            return ExperimentStatus.RUNNING
        if (
            any(
                variant.run_status is not EvaluationRunStatus.COMPLETED for variant in self.variants
            )
            or self.arena_status is ArenaStatus.FAILED
        ):
            return ExperimentStatus.FAILED
        return ExperimentStatus.COMPLETED

    @property
    def runs_finished(self) -> bool:
        """Return whether every variant run reached a terminal state."""
        return all(variant.finished for variant in self.variants)

    def start_arena(self, started_at: datetime) -> None:
        """Mark the pending arena as being judged."""
        self._require_arena(ArenaStatus.PENDING)
        self.arena_status = ArenaStatus.RUNNING
        self.updated_at = started_at

    def complete_arena(self, matches: tuple[ArenaMatch, ...], finished_at: datetime) -> None:
        """Store the judged matches of a running arena."""
        self._require_arena(ArenaStatus.RUNNING)
        names = {variant.name for variant in self.variants}
        if any(not set(match.contestants) <= names for match in matches):
            raise ValidationError("arena matches can only involve experiment variants")
        self.arena_matches = matches
        self.arena_status = ArenaStatus.COMPLETED
        self.updated_at = finished_at

    def fail_arena(self, error: str, finished_at: datetime) -> None:
        """Record why a pending or running arena could not be judged."""
        if self.arena_status not in _ACTIVE_ARENA_STATUSES:
            raise ValidationError(f"cannot fail an arena in status {self.arena_status.value}")
        self.arena_error = error[:MAX_EXPERIMENT_TEXT_LENGTH]
        self.arena_status = ArenaStatus.FAILED
        self.updated_at = finished_at

    def _require_arena(self, expected: ArenaStatus) -> None:
        if self.arena_status is not expected:
            raise ValidationError(
                f"arena must be {expected.value} but is {self.arena_status.value}"
            )

    def _validate(self) -> None:
        if not self.name.strip() or len(self.name) > MAX_EXPERIMENT_NAME_LENGTH:
            raise ValidationError(
                f"experiment name must have between 1 and {MAX_EXPERIMENT_NAME_LENGTH} characters"
            )
        if self.description is not None and len(self.description) > MAX_EXPERIMENT_TEXT_LENGTH:
            raise ValidationError(
                f"experiment description must have at most {MAX_EXPERIMENT_TEXT_LENGTH} characters"
            )
        if not MIN_VARIANTS <= len(self.variants) <= MAX_VARIANTS:
            raise ValidationError(
                f"an experiment needs between {MIN_VARIANTS} and {MAX_VARIANTS} variants"
            )
        names = [variant.name for variant in self.variants]
        if len(set(names)) != len(names):
            raise ValidationError("variant names must be unique within the experiment")
        if len({variant.run_id for variant in self.variants}) != len(self.variants):
            raise ValidationError("each variant must be evaluated by its own run")
        if self.baseline_variant not in names:
            raise ValidationError("the baseline variant must be one of the experiment variants")
        if not 1 <= self.repetitions <= MAX_EXPERIMENT_REPETITIONS:
            raise ValidationError(
                f"experiment repetitions must be between 1 and {MAX_EXPERIMENT_REPETITIONS}"
            )
        self._validate_arena()

    def _validate_arena(self) -> None:
        if self.arena_criteria is not None and not (
            self.arena_criteria.strip() and len(self.arena_criteria) <= MAX_EXPERIMENT_TEXT_LENGTH
        ):
            raise ValidationError(
                f"arena criteria must have between 1 and {MAX_EXPERIMENT_TEXT_LENGTH} characters"
            )
        if (self.arena_criteria is None) != (self.arena_status is ArenaStatus.NOT_REQUESTED):
            raise ValidationError("arena criteria and arena status are inconsistent")
