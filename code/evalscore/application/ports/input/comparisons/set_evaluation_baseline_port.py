from typing import Protocol

from evalscore.application.commands.comparisons import SetEvaluationBaselineCommand
from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline


class SetEvaluationBaselinePort(Protocol):
    """Set a COMPLETED run as the baseline of its evaluation."""

    async def execute(self, command: SetEvaluationBaselineCommand) -> EvaluationBaseline:
        """Set a COMPLETED run as the baseline of its evaluation."""
        ...
