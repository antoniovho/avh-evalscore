"""Stable error codes and default descriptions for Evalscore domain failures."""

from enum import Enum


class DomainError(Enum):
    """One catalog entry per concrete domain exception."""

    VALIDATION_ERROR = ("VALIDATION_ERROR", "A value violates a domain invariant")
    ENTITY_NOT_FOUND = ("ENTITY_NOT_FOUND", "Entity not found")
    INVALID_RUN_TRANSITION = (
        "INVALID_RUN_TRANSITION",
        "Invalid evaluation run state transition",
    )
    EVALUATION_CONFIGURATION_UNAVAILABLE = (
        "EVALUATION_CONFIGURATION_UNAVAILABLE",
        "Evaluation configuration is unavailable",
    )
    INVALID_JSONL = ("INVALID_JSONL", "Invalid JSONL document")
    INVALID_EVALUATION_CASE = ("INVALID_EVALUATION_CASE", "Invalid evaluation case")
    PAYLOAD_TOO_LARGE = ("PAYLOAD_TOO_LARGE", "Payload Too Large")
    JUDGE_REQUIRED = ("JUDGE_REQUIRED", "A judge is required by the scorecard metrics")
    INVALID_EVALUATION_RESULT = (
        "INVALID_EVALUATION_RESULT",
        "An evaluation result violates a domain invariant",
    )
    INVALID_EVALUATION_TRACE = (
        "INVALID_EVALUATION_TRACE",
        "An evaluation trace violates a domain invariant",
    )
    TARGET_INVOCATION_FAILED = (
        "TARGET_INVOCATION_FAILED",
        "The target failed after producing part of its trace",
    )
    PROMPT_NAME_CONFLICT = ("PROMPT_NAME_CONFLICT", "A prompt with that name already exists")
    EXPERIMENT_NOT_FINISHED = (
        "EXPERIMENT_NOT_FINISHED",
        "The experiment is still running",
    )
    EVALUATION_RUN_NOT_COMPLETED = (
        "EVALUATION_RUN_NOT_COMPLETED",
        "The evaluation run has not completed",
    )

    @property
    def code(self) -> str:
        """Return the stable machine-readable identifier."""
        return self.value[0]

    @property
    def message(self) -> str:
        """Return the default safe description."""
        return self.value[1]
