from typing import Protocol

from evalscore.application.queries.experiments import ExperimentPage, ListExperimentsQuery


class ListExperimentsPort(Protocol):
    """Inbound port for listing experiments."""

    async def execute(self, query: ListExperimentsQuery) -> ExperimentPage:
        """Return one page of experiments."""
        ...
