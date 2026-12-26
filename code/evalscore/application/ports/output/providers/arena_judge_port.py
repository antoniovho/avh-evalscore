from collections.abc import Mapping
from typing import Protocol

from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.evaluations.scorecard import JudgeConfiguration


class ArenaJudgePort(Protocol):
    """Asks a judge model which of several outputs for one case is best."""

    async def compare(
        self,
        judge: JudgeConfiguration,
        criteria: str,
        evaluation_case: EvaluationCase,
        outputs: Mapping[str, str],
    ) -> str:
        """Return the name of the preferred output; ``outputs`` maps contestant to output."""
        ...
