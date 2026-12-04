from datetime import UTC, datetime
from uuid import uuid4

from evalscore.domain.model.evaluations.evaluation import (
    DeepEvalMetricKind,
    Evaluation,
    EvaluatorConfiguration,
    TargetConfiguration,
    TargetKind,
)

NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


def _evaluation(metric: DeepEvalMetricKind) -> Evaluation:
    return Evaluation(
        identifier=uuid4(),
        name="Quality",
        description=None,
        target=TargetConfiguration(kind=TargetKind.HTTP, profile="runtime"),
        evaluator=EvaluatorConfiguration(
            profile="judge",
            model="openai/gpt-4.1-mini",
            metric=metric,
            criteria="Answer correctly." if metric is DeepEvalMetricKind.G_EVAL else None,
            threshold=0.8,
        ),
        repetitions=1,
        concurrency=1,
        created_at=NOW,
        updated_at=NOW,
    )
