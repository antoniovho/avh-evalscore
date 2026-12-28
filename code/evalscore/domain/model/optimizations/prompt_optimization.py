"""Durable prompt optimization over immutable evaluation evidence."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_template import (
    PromptMessage,
    template_variables,
    validate_messages,
)

OPTIMIZATION_TIMEOUT_SECONDS = 1800
OPTIMIZATION_LEASE = timedelta(seconds=OPTIMIZATION_TIMEOUT_SECONDS + 60)


class OptimizationStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


@dataclass(frozen=True)
class OptimizationSettings:
    iterations: int = 3
    max_candidates: int = 3
    random_seed: int = 0

    def __post_init__(self) -> None:
        for name, value, low, high in (
            ("iterations", self.iterations, 1, 10),
            ("max candidates", self.max_candidates, 1, 5),
            ("random seed", self.random_seed, 0, 2147483647),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ValidationError(f"optimization {name} must be between {low} and {high}")


@dataclass
class PromptOptimization:
    identifier: UUID
    source_run: EvaluationRun
    metric_ids: tuple[str, ...]
    training_case_ids: tuple[UUID, ...]
    settings: OptimizationSettings
    status: OptimizationStatus
    created_at: datetime
    updated_at: datetime
    candidate_versions: tuple[int, ...] = ()
    changed_from_base: tuple[bool, ...] = ()
    error: str | None = None

    @property
    def base_messages(self) -> tuple[PromptMessage, ...]:
        prompt = self.source_run.prompt_snapshot
        if prompt is None or not prompt.messages:
            raise ValidationError("optimization requires a LOCAL prompt snapshot with messages")
        return prompt.messages

    def validate_candidate(self, messages: tuple[PromptMessage, ...]) -> None:
        validate_messages(messages)
        if set(template_variables(messages)) != set(template_variables(self.base_messages)):
            raise ValidationError("optimized prompt must preserve the base template variables")

    def complete(self, candidates: tuple[tuple[PromptMessage, ...], ...], now: datetime) -> None:
        if self.status is not OptimizationStatus.RUNNING:
            raise ValidationError("only a running optimization can complete")
        if not 1 <= len(candidates) <= self.settings.max_candidates:
            raise ValidationError("optimizer returned an invalid number of candidates")
        for messages in candidates:
            self.validate_candidate(messages)
        self.candidate_versions = tuple(range(1, len(candidates) + 1))
        self.changed_from_base = tuple(messages != self.base_messages for messages in candidates)
        self.status = OptimizationStatus.COMPLETED
        self.updated_at = now

    def fail(self, message: str, now: datetime) -> None:
        self.status = OptimizationStatus.FAILED
        self.error = message
        self.updated_at = now
