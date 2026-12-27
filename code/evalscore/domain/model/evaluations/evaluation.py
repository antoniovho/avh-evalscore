"""Evaluation definitions and their target configuration."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from evalscore.domain.model.evaluations.agent_toolset import (
    DEFAULT_MAX_AGENT_TURNS,
    MAX_AGENT_TURNS,
    MIN_AGENT_TURNS,
    AgentToolset,
    ModelParameters,
)
from evalscore.domain.model.evaluations.scorecard import Scorecard
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_reference import PromptRef


class TargetKind(StrEnum):
    """Supported ways to invoke the system under evaluation."""

    LITELLM = "LITELLM"
    HTTP = "HTTP"
    AILLM_RUNTIME = "AILLM_RUNTIME"


@dataclass(frozen=True)
class TargetConfiguration:
    """Stable reference to a configured target without embedding secrets."""

    kind: TargetKind
    profile: str
    model: str | None = None
    parameters: ModelParameters | None = None
    toolset: AgentToolset | None = None
    max_agent_turns: int = DEFAULT_MAX_AGENT_TURNS
    prompt: PromptRef | None = None

    def __post_init__(self) -> None:
        if not self.profile.strip():
            raise ValidationError("target profile cannot be empty")
        if self.kind in {TargetKind.LITELLM, TargetKind.AILLM_RUNTIME} and not self.model:
            raise ValidationError(f"a {self.kind.value} target requires a model")
        if self.kind is TargetKind.HTTP and self.model is not None:
            raise ValidationError("an HTTP target cannot define a model")
        if self.kind is not TargetKind.LITELLM and (
            self.parameters is not None
            or self.toolset is not None
            or self.max_agent_turns != DEFAULT_MAX_AGENT_TURNS
            or self.prompt is not None
        ):
            raise ValidationError(
                f"a {self.kind.value} target cannot define parameters, toolset, maxAgentTurns"
                " or prompt"
            )
        if not MIN_AGENT_TURNS <= self.max_agent_turns <= MAX_AGENT_TURNS:
            raise ValidationError(
                f"target maxAgentTurns must be between {MIN_AGENT_TURNS} and {MAX_AGENT_TURNS}"
            )

    @property
    def runs_as_agent(self) -> bool:
        """Return whether the target answers simulated tool calls in an agent loop."""
        return self.toolset is not None


@dataclass
class Evaluation:
    """Aggregate root that owns authoring configuration and evaluation cases."""

    identifier: UUID
    name: str
    description: str | None
    target: TargetConfiguration
    scorecard: Scorecard
    repetitions: int
    concurrency: int
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        self._validate_configuration()

    def update(
        self,
        name: str,
        description: str | None,
        target: TargetConfiguration,
        scorecard: Scorecard,
        repetitions: int,
        concurrency: int,
        updated_at: datetime,
    ) -> None:
        """Replace mutable authoring configuration while preserving aggregate identity."""
        self.name = name
        self.description = description
        self.target = target
        self.scorecard = scorecard
        self.repetitions = repetitions
        self.concurrency = concurrency
        self.updated_at = updated_at
        self._validate_configuration()

    def _validate_configuration(self) -> None:
        if not self.name.strip():
            raise ValidationError("evaluation name cannot be empty")
        if not 1 <= self.repetitions <= 100:
            raise ValidationError("evaluation repetitions must be between one and one hundred")
        if not 1 <= self.concurrency <= 20:
            raise ValidationError("evaluation concurrency must be between one and twenty")
