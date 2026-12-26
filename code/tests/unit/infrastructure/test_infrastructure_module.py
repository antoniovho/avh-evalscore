import pytest
from opyoid import Injector

from evalscore.application.ports.output.evaluation_runs.evaluation_run_cancellation_port import (
    EvaluationRunCancellationPort,
)
from evalscore.application.ports.output.persistence.comparisons.evaluation_baseline_repository_port import (  # noqa: E501
    EvaluationBaselineRepositoryPort,
)
from evalscore.application.ports.output.persistence.comparisons.gate_policy_repository_port import (  # noqa: E501
    GatePolicyRepositoryPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.persistence.experiments.experiment_repository_port import (  # noqa: E501
    ExperimentRepositoryPort,
)
from evalscore.application.ports.output.persistence.prompts.prompt_repository_port import (
    PromptRepositoryPort,
)
from evalscore.application.ports.output.providers.arena_judge_port import ArenaJudgePort
from evalscore.application.ports.output.providers.evaluation_availability_port import (
    EvaluationAvailabilityPort,
)
from evalscore.application.ports.output.providers.evaluation_engine_port import EvaluationEnginePort
from evalscore.application.ports.output.providers.remote_prompt_registry_port import (
    RemotePromptRegistryPort,
)
from evalscore.application.ports.output.providers.target_invoker_resolver_port import (
    TargetInvokerResolverPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.ports.output.system.identifier_generator_port import (
    IdentifierGeneratorPort,
)
from evalscore.infrastructure.adapters.output.comparisons.persistence.comparison_settings_persistence_adapter import (  # noqa: E501
    EvaluationBaselinePersistenceAdapter,
    GatePolicyPersistenceAdapter,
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
from evalscore.infrastructure.adapters.output.experiments.persistence.experiment_persistence_adapter import (  # noqa: E501
    ExperimentPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.prompt_persistence_adapter import (  # noqa: E501
    PromptPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.providers.availability_adapter import (
    ProviderAvailabilityAdapter,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.arena_judge_adapter import (
    DeepEvalArenaJudgeAdapter,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.evaluation_engine_adapter import (
    DeepEvalEvaluationEngineAdapter,
)
from evalscore.infrastructure.adapters.output.providers.litellm.prompt_registry_adapter import (
    LiteLLMPromptRegistryAdapter,
)
from evalscore.infrastructure.adapters.output.providers.target_invoker_resolver_adapter import (
    ProviderTargetInvokerResolverAdapter,
)
from evalscore.infrastructure.adapters.output.system import system


class TestInfrastructureModule:
    @pytest.mark.parametrize(
        ("port", "implementation"),
        [
            (EvaluationBaselineRepositoryPort, EvaluationBaselinePersistenceAdapter),
            (GatePolicyRepositoryPort, GatePolicyPersistenceAdapter),
            (ExperimentRepositoryPort, ExperimentPersistenceAdapter),
            (ArenaJudgePort, DeepEvalArenaJudgeAdapter),
            (EvaluationRepositoryPort, EvaluationPersistenceAdapter),
            (
                run_repository_port.EvaluationRunRepositoryPort,
                EvaluationRunPersistenceAdapter,
            ),
            (TargetInvokerResolverPort, ProviderTargetInvokerResolverAdapter),
            (EvaluationAvailabilityPort, ProviderAvailabilityAdapter),
            (EvaluationEnginePort, DeepEvalEvaluationEngineAdapter),
            (EvaluationRunCancellationPort, EvaluationRunCancellationRegistry),
            (ClockPort, system.SystemClock),
            (IdentifierGeneratorPort, system.UUID4IdentifierGenerator),
            (PromptRepositoryPort, PromptPersistenceAdapter),
            (RemotePromptRegistryPort, LiteLLMPromptRegistryAdapter),
        ],
        ids=lambda value: value.__name__,
    )
    async def test_when_outbound_port_is_requested_expect_configured_adapter(
        self, configured_injector: Injector, port: type, implementation: type
    ) -> None:
        instance = configured_injector.inject(port)

        assert isinstance(instance, implementation)
        assert configured_injector.inject(port) is instance
