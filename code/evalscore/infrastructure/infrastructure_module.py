"""Opyoid bindings for Evalscore's outbound infrastructure adapters."""

from opyoid import Module

from evalscore.application.ports.output.evaluation_runs.evaluation_run_cancellation_port import (
    EvaluationRunCancellationPort,
)
from evalscore.application.ports.output.health.database_health_port import DatabaseHealthPort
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
from evalscore.application.ports.output.persistence.optimizations.prompt_optimization_repository_port import (  # noqa: E501
    PromptOptimizationRepositoryPort,
)
from evalscore.application.ports.output.persistence.prompts.prompt_repository_port import (
    PromptRepositoryPort,
)
from evalscore.application.ports.output.persistence.reliability.annotation_repository_port import (
    AnnotationRepositoryPort,
)
from evalscore.application.ports.output.persistence.traces.imported_trace_repository_port import (
    ImportedTraceRepositoryPort,
)
from evalscore.application.ports.output.providers.arena_judge_port import ArenaJudgePort
from evalscore.application.ports.output.providers.evaluation_availability_port import (
    EvaluationAvailabilityPort,
)
from evalscore.application.ports.output.providers.evaluation_engine_port import EvaluationEnginePort
from evalscore.application.ports.output.providers.profile_catalog_port import ProfileCatalogPort
from evalscore.application.ports.output.providers.prompt_optimizer_port import PromptOptimizerPort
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
from evalscore.config import PostgresDatabaseSettings, ProviderProfilesSettings, TraceSettings
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_database_configuration import (  # noqa: E501
    PostgresDatabaseConfiguration,
)
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.comparisons.persistence.comparison_settings_persistence_adapter import (  # noqa: E501
    EvaluationBaselinePersistenceAdapter,
    GatePolicyPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.comparisons.persistence.repositories.comparison_settings_repository import (  # noqa: E501
    EvaluationBaselineRepository,
    GatePolicyRepository,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.cancellation.evaluation_run_cancellation_registry import (  # noqa: E501
    EvaluationRunCancellationRegistry,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.evaluation_run_persistence_adapter import (  # noqa: E501
    EvaluationRunPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.repositories.evaluation_run_repository import (  # noqa: E501
    EvaluationRunRepository,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.evaluation_persistence_adapter import (  # noqa: E501
    EvaluationPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.repositories.evaluation_repository import (  # noqa: E501
    EvaluationRepository,
)
from evalscore.infrastructure.adapters.output.experiments.persistence.experiment_persistence_adapter import (  # noqa: E501
    ExperimentPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.experiments.persistence.repositories.experiment_repository import (  # noqa: E501
    ExperimentRepository,
)
from evalscore.infrastructure.adapters.output.health.postgres_health_adapter import (
    PostgresHealthAdapter,
)
from evalscore.infrastructure.adapters.output.optimizations.persistence.prompt_optimization_persistence_adapter import (  # noqa: E501
    PromptOptimizationPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.optimizations.persistence.repositories.prompt_optimization_repository import (  # noqa: E501
    PromptOptimizationRepository,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.prompt_persistence_adapter import (  # noqa: E501
    PromptPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.repositories.prompt_repository import (  # noqa: E501
    PromptRepository,
)
from evalscore.infrastructure.adapters.output.providers.aillm_runtime import (
    target_invoker_adapter as aillm_adapter,
)
from evalscore.infrastructure.adapters.output.providers.availability_adapter import (
    ProviderAvailabilityAdapter,
)
from evalscore.infrastructure.adapters.output.providers.catalog.profile_catalog_adapter import (
    ProviderProfileCatalogAdapter,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.arena_judge_adapter import (
    DeepEvalArenaJudgeAdapter,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.evaluation_engine_adapter import (
    DeepEvalEvaluationEngineAdapter,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.judge_models import (
    JudgeModelResolver,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.prompt_optimizer_adapter import (
    DeepEvalPromptOptimizerAdapter,
)
from evalscore.infrastructure.adapters.output.providers.http.target_invoker_adapter import (
    HttpTargetInvokerAdapter,
)
from evalscore.infrastructure.adapters.output.providers.litellm.prompt_registry_adapter import (
    LiteLLMPromptRegistryAdapter,
)
from evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter import (
    LiteLLMTargetInvokerAdapter,
)
from evalscore.infrastructure.adapters.output.providers.target_invoker_resolver_adapter import (
    ProviderTargetInvokerResolverAdapter,
)
from evalscore.infrastructure.adapters.output.reliability.persistence.annotation_persistence_adapter import (  # noqa: E501
    AnnotationPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.reliability.persistence.repositories.annotation_repository import (  # noqa: E501
    AnnotationRepository,
)
from evalscore.infrastructure.adapters.output.system.system import (
    SystemClock,
    UUID4IdentifierGenerator,
)
from evalscore.infrastructure.adapters.output.traces.persistence.imported_trace_persistence_adapter import (  # noqa: E501
    ImportedTracePersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.traces.persistence.repositories.imported_trace_repository import (  # noqa: E501
    ImportedTraceRepository,
)


class DatabaseModule(Module):
    """Bind PostgreSQL settings and persistence adapters."""

    def configure(self) -> None:
        self.bind(ImportedTraceRepository)
        self.bind(ImportedTraceRepositoryPort, to_class=ImportedTracePersistenceAdapter)
        self.bind(PostgresDatabaseSettings, to_instance=PostgresDatabaseSettings())
        self.bind(TraceSettings, to_instance=TraceSettings())
        self.bind(PostgresDatabaseConfiguration)
        self.bind(PostgresSessionProvider)
        self.bind(DatabaseHealthPort, to_class=PostgresHealthAdapter)
        self.bind(EvaluationRepository)
        self.bind(EvaluationRunRepository)
        self.bind(AnnotationRepository)
        self.bind(AnnotationRepositoryPort, to_class=AnnotationPersistenceAdapter)
        self.bind(PromptRepository)
        self.bind(PromptRepositoryPort, to_class=PromptPersistenceAdapter)
        self.bind(EvaluationBaselineRepository)
        self.bind(EvaluationBaselineRepositoryPort, to_class=EvaluationBaselinePersistenceAdapter)
        self.bind(GatePolicyRepository)
        self.bind(GatePolicyRepositoryPort, to_class=GatePolicyPersistenceAdapter)
        self.bind(PromptOptimizationRepository)
        self.bind(PromptOptimizationRepositoryPort, to_class=PromptOptimizationPersistenceAdapter)
        self.bind(ExperimentRepository)
        self.bind(ExperimentRepositoryPort, to_class=ExperimentPersistenceAdapter)
        self.bind(EvaluationRepositoryPort, to_class=EvaluationPersistenceAdapter)
        self.bind(
            run_repository_port.EvaluationRunRepositoryPort,
            to_class=EvaluationRunPersistenceAdapter,
        )


class ProviderModule(Module):
    """Bind target, judge, and availability adapters."""

    def configure(self) -> None:
        self.bind(ProviderProfilesSettings, to_instance=ProviderProfilesSettings())
        self.bind(LiteLLMTargetInvokerAdapter)
        self.bind(HttpTargetInvokerAdapter)
        self.bind(aillm_adapter.AillmRuntimeTargetInvokerAdapter)
        self.bind(TargetInvokerResolverPort, to_class=ProviderTargetInvokerResolverAdapter)
        self.bind(ProfileCatalogPort, to_class=ProviderProfileCatalogAdapter)
        self.bind(RemotePromptRegistryPort, to_class=LiteLLMPromptRegistryAdapter)
        self.bind(EvaluationAvailabilityPort, to_class=ProviderAvailabilityAdapter)
        self.bind(JudgeModelResolver)
        self.bind(EvaluationEnginePort, to_class=DeepEvalEvaluationEngineAdapter)
        self.bind(PromptOptimizerPort, to_class=DeepEvalPromptOptimizerAdapter)
        self.bind(ArenaJudgePort, to_class=DeepEvalArenaJudgeAdapter)


class SystemModule(Module):
    """Bind process-local system services."""

    def configure(self) -> None:
        cancellations = EvaluationRunCancellationRegistry()
        self.bind(EvaluationRunCancellationRegistry, to_instance=cancellations)
        self.bind(EvaluationRunCancellationPort, to_instance=cancellations)
        self.bind(ClockPort, to_class=SystemClock)
        self.bind(IdentifierGeneratorPort, to_class=UUID4IdentifierGenerator)


class InfrastructureModule(Module):
    """Root module for all outbound infrastructure adapters."""

    def configure(self) -> None:
        self.install(DatabaseModule)
        self.install(ProviderModule)
        self.install(SystemModule)
