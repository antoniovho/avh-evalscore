from evalscore.application.ports.output.providers.target_invoker_port import TargetInvokerPort
from evalscore.application.ports.output.providers.target_invoker_resolver_port import (
    TargetInvokerResolverPort,
)
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetKind,
)
from evalscore.infrastructure.adapters.output.providers.aillm_runtime import (
    target_invoker_adapter as aillm_adapter,
)
from evalscore.infrastructure.adapters.output.providers.http.target_invoker_adapter import (
    HttpTargetInvokerAdapter,
)
from evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter import (
    LiteLLMTargetInvokerAdapter,
)


class ProviderTargetInvokerResolverAdapter(TargetInvokerResolverPort):
    """Select the target adapter from the evaluation's target kind."""

    def __init__(
        self,
        litellm: LiteLLMTargetInvokerAdapter,
        http: HttpTargetInvokerAdapter,
        aillm_runtime: aillm_adapter.AillmRuntimeTargetInvokerAdapter,
    ) -> None:
        self._litellm = litellm
        self._http = http
        self._aillm_runtime = aillm_runtime

    def resolve(self, evaluation: Evaluation) -> TargetInvokerPort:
        """Return the configured target adapter."""
        if evaluation.target.kind is TargetKind.LITELLM:
            return self._litellm
        if evaluation.target.kind is TargetKind.AILLM_RUNTIME:
            return self._aillm_runtime
        return self._http
