import pytest
from opyoid import Injector

from evalscore.application.ports.output.evaluation_runs.evaluation_run_cancellation_port import (
    EvaluationRunCancellationPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.providers.evaluation_availability_port import (
    EvaluationAvailabilityPort,
)
from evalscore.application.ports.output.providers.evaluation_engine_port import EvaluationEnginePort
from evalscore.application.ports.output.providers.target_invoker_resolver_port import (
    TargetInvokerResolverPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.ports.output.system.identifier_generator_port import (
    IdentifierGeneratorPort,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.cancellation.evaluation_run_cancellation_registry import (  # noqa: E501
    EvaluationRunCancellationRegistry,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.evaluation_run_persistence_adapter import (  # noqa: E501
    EvaluationRunPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.evaluation_persistence_adapter import (  # noqa: E501
    EvaluationPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.evaluation_engine_adapter import (
    DeepEvalEvaluationEngineAdapter,
)
from evalscore.infrastructure.adapters.output.providers.litellm.availability_adapter import (
    LiteLLMAvailabilityAdapter,
)
from evalscore.infrastructure.adapters.output.providers.target_invoker_resolver_adapter import (
    ProviderTargetInvokerResolverAdapter,
)
from evalscore.infrastructure.adapters.output.system import system


class TestInfrastructureModule:
    @pytest.mark.parametrize(
        ("port", "implementation"),
        [
            (EvaluationRepositoryPort, EvaluationPersistenceAdapter),
            (
                run_repository_port.EvaluationRunRepositoryPort,
                EvaluationRunPersistenceAdapter,
            ),
            (TargetInvokerResolverPort, ProviderTargetInvokerResolverAdapter),
            (EvaluationAvailabilityPort, LiteLLMAvailabilityAdapter),
            (EvaluationEnginePort, DeepEvalEvaluationEngineAdapter),
            (EvaluationRunCancellationPort, EvaluationRunCancellationRegistry),
            (ClockPort, system.SystemClock),
            (IdentifierGeneratorPort, system.UUID4IdentifierGenerator),
        ],
        ids=lambda value: value.__name__,
    )
    async def test_when_outbound_port_is_requested_expect_configured_adapter(
        self, configured_injector: Injector, port: type, implementation: type
    ) -> None:
        instance = configured_injector.inject(port)

        assert isinstance(instance, implementation)
        assert configured_injector.inject(port) is instance
