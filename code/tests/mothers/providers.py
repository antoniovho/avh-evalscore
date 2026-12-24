from datetime import UTC, datetime
from uuid import uuid4

from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.scorecard import Scorecard
from tests.mothers.evaluations import a_scorecard

NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


def _evaluation(scorecard: Scorecard | None = None) -> Evaluation:
    return Evaluation(
        identifier=uuid4(),
        name="Quality",
        description=None,
        target=TargetConfiguration(kind=TargetKind.HTTP, profile="runtime"),
        scorecard=scorecard or a_scorecard(),
        repetitions=1,
        concurrency=1,
        created_at=NOW,
        updated_at=NOW,
    )
