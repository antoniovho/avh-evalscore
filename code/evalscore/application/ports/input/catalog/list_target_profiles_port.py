from typing import Protocol

from evalscore.application.services.catalog import TargetProfileDescriptor
from evalscore.domain.model.evaluations.evaluation import TargetKind


class ListTargetProfilesPort(Protocol):
    """Inbound port for listing configured target profiles."""

    def execute(self, kind: TargetKind | None = None) -> tuple[TargetProfileDescriptor, ...]:
        """Return the configured target profiles, optionally of one kind."""
        ...
