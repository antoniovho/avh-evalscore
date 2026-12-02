from typing import Protocol

from evalscore.application.ports.output.providers.target_invoker_port import TargetInvokerPort
from evalscore.domain.model.evaluations.evaluation import Evaluation


class TargetInvokerResolverPort(Protocol):
    """Selects the target adapter configured by an evaluation."""

    def resolve(self, evaluation: Evaluation) -> TargetInvokerPort:
        """Return the target invoker for an evaluation."""
        ...
