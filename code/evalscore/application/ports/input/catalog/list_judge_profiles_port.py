from typing import Protocol

from evalscore.application.services.catalog import JudgeProfileDescriptor


class ListJudgeProfilesPort(Protocol):
    """Inbound port for listing configured judge profiles."""

    def execute(self) -> tuple[JudgeProfileDescriptor, ...]:
        """Return the configured judge profiles."""
        ...
