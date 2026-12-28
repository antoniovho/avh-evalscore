from typing import Protocol

from evalscore.application.services.availability import EvaluationAvailability
from evalscore.domain.model.evaluations.evaluation import Evaluation


class EvaluationAvailabilityPort(Protocol):
    """Checks whether the configured judge and target are currently usable."""

    async def check(
        self, evaluation: Evaluation, *, include_target: bool = True
    ) -> EvaluationAvailability:
        """Return normalized availability evidence without exposing provider details."""
        ...
