from typing import Protocol

from evalscore.domain.model.evaluations.metric_catalog import MetricDefinition


class ListMetricsPort(Protocol):
    """Inbound port for listing the metrics an evaluator can apply."""

    def execute(self) -> tuple[MetricDefinition, ...]:
        """Return every supported metric."""
        ...
