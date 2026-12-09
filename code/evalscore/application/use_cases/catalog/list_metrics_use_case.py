from evalscore.application.ports.input.catalog.list_metrics_port import ListMetricsPort
from evalscore.domain.model.evaluations.metric_catalog import METRIC_CATALOG, MetricDefinition


class ListMetricsUseCase(ListMetricsPort):
    """List the static metric catalog."""

    def execute(self) -> tuple[MetricDefinition, ...]:
        """Return every supported metric."""
        return METRIC_CATALOG
