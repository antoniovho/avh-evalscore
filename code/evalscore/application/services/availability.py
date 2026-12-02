"""Provider-neutral availability values used to preflight an evaluation configuration."""

from dataclasses import dataclass
from enum import StrEnum

from evalscore.domain.model.exceptions.evaluation_configuration_unavailable_error import (
    EvaluationConfigurationUnavailableError,
)


class AvailabilityStatus(StrEnum):
    """The confidence level of a configuration availability check."""

    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class ModelAvailability:
    """Normalized availability of a model requested through a named profile."""

    role: str
    profile: str
    model: str
    status: AvailabilityStatus
    detail: str | None = None


@dataclass(frozen=True)
class EvaluationAvailability:
    """All model availability evidence collected for one evaluation configuration."""

    checks: tuple[ModelAvailability, ...]

    def require_available(self) -> None:
        """Reject configurations with a definitively unavailable model."""
        unavailable = tuple(
            check for check in self.checks if check.status is AvailabilityStatus.UNAVAILABLE
        )
        if not unavailable:
            return
        descriptions = "; ".join(
            f"{check.role} model '{check.model}' via profile '{check.profile}'"
            + (f": {check.detail}" if check.detail else "")
            for check in unavailable
        )
        raise EvaluationConfigurationUnavailableError(descriptions)
