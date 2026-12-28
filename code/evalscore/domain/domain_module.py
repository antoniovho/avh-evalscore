"""Opyoid bindings for Evalscore's inbound application ports.

Ports deliberately remain in ``application/ports``. This module follows the
reference project's composition layout without moving that public boundary.
"""

from opyoid import Module

from evalscore.application.ports.input.catalog.get_target_profile_prompt_port import (
    GetTargetProfilePromptPort,
)
from evalscore.application.ports.input.catalog.list_judge_profile_models_port import (
    ListJudgeProfileModelsPort,
)
from evalscore.application.ports.input.catalog.list_judge_profiles_port import ListJudgeProfilesPort
from evalscore.application.ports.input.catalog.list_metrics_port import ListMetricsPort
from evalscore.application.ports.input.catalog.list_target_profile_models_port import (
    ListTargetProfileModelsPort,
)
from evalscore.application.ports.input.catalog.list_target_profile_prompts_port import (
    ListTargetProfilePromptsPort,
)
from evalscore.application.ports.input.catalog.list_target_profiles_port import (
    ListTargetProfilesPort,
)
from evalscore.application.ports.input.comparisons.compare_evaluation_run_port import (
    CompareEvaluationRunPort,
)
from evalscore.application.ports.input.comparisons.delete_evaluation_baseline_port import (
    DeleteEvaluationBaselinePort,
)
from evalscore.application.ports.input.comparisons.delete_gate_policy_port import (
    DeleteGatePolicyPort,
)
from evalscore.application.ports.input.comparisons.get_evaluation_baseline_port import (
    GetEvaluationBaselinePort,
)
from evalscore.application.ports.input.comparisons.get_evaluation_run_gate_port import (
    GetEvaluationRunGatePort,
)
from evalscore.application.ports.input.comparisons.get_gate_policy_port import (
    GetGatePolicyPort,
)
from evalscore.application.ports.input.comparisons.set_evaluation_baseline_port import (
    SetEvaluationBaselinePort,
)
from evalscore.application.ports.input.comparisons.set_gate_policy_port import (
    SetGatePolicyPort,
)
from evalscore.application.ports.input.evaluation_runs.cancel_evaluation_run_port import (
    CancelEvaluationRunPort,
)
from evalscore.application.ports.input.evaluation_runs.get_evaluation_result_trace_port import (
    GetEvaluationResultTracePort,
)
from evalscore.application.ports.input.evaluation_runs.get_evaluation_run_port import (
    GetEvaluationRunPort,
)
from evalscore.application.ports.input.evaluation_runs.list_evaluation_case_runs_port import (
    ListEvaluationCaseRunsPort,
)
from evalscore.application.ports.input.evaluation_runs.list_evaluation_run_results_port import (
    ListEvaluationRunResultsPort,
)
from evalscore.application.ports.input.evaluation_runs.list_evaluation_runs_port import (
    ListEvaluationRunsPort,
)
from evalscore.application.ports.input.evaluation_runs.process_next_evaluation_run_port import (
    ProcessNextEvaluationRunPort,
)
from evalscore.application.ports.input.evaluation_runs.schedule_evaluation_case_run_port import (
    ScheduleEvaluationCaseRunPort,
)
from evalscore.application.ports.input.evaluation_runs.schedule_evaluation_run_port import (
    ScheduleEvaluationRunPort,
)
from evalscore.application.ports.input.evaluations.create_evaluation_case_port import (
    CreateEvaluationCasePort,
)
from evalscore.application.ports.input.evaluations.create_evaluation_port import (
    CreateEvaluationPort,
)
from evalscore.application.ports.input.evaluations.export_evaluation_cases_port import (
    ExportEvaluationCasesPort,
)
from evalscore.application.ports.input.evaluations.get_evaluation_case_port import (
    GetEvaluationCasePort,
)
from evalscore.application.ports.input.evaluations.get_evaluation_port import GetEvaluationPort
from evalscore.application.ports.input.evaluations.import_evaluation_cases_port import (
    ImportEvaluationCasesPort,
)
from evalscore.application.ports.input.evaluations.list_evaluation_cases_port import (
    ListEvaluationCasesPort,
)
from evalscore.application.ports.input.evaluations.list_evaluations_port import ListEvaluationsPort
from evalscore.application.ports.input.evaluations.update_evaluation_case_port import (
    UpdateEvaluationCasePort,
)
from evalscore.application.ports.input.evaluations.update_evaluation_port import (
    UpdateEvaluationPort,
)
from evalscore.application.ports.input.experiments.create_experiment_port import (
    CreateExperimentPort,
)
from evalscore.application.ports.input.experiments.get_experiment_leaderboard_port import (
    GetExperimentLeaderboardPort,
)
from evalscore.application.ports.input.experiments.get_experiment_port import GetExperimentPort
from evalscore.application.ports.input.experiments.list_experiments_port import (
    ListExperimentsPort,
)
from evalscore.application.ports.input.experiments.process_next_experiment_arena_port import (
    ProcessNextExperimentArenaPort,
)
from evalscore.application.ports.input.health.get_readiness_port import GetReadinessPort
from evalscore.application.ports.input.optimizations.create_optimization_experiment_port import (
    CreateOptimizationExperimentPort,
)
from evalscore.application.ports.input.optimizations.create_prompt_optimization_port import (
    CreatePromptOptimizationPort,
)
from evalscore.application.ports.input.optimizations.get_prompt_optimization_port import (
    GetPromptOptimizationPort,
)
from evalscore.application.ports.input.optimizations.list_prompt_optimizations_port import (
    ListPromptOptimizationsPort,
)
from evalscore.application.ports.input.optimizations.process_next_prompt_optimization_port import (
    ProcessNextPromptOptimizationPort,
)
from evalscore.application.ports.input.prompts.create_prompt_port import CreatePromptPort
from evalscore.application.ports.input.prompts.create_prompt_version_port import (
    CreatePromptVersionPort,
)
from evalscore.application.ports.input.prompts.get_prompt_port import GetPromptPort
from evalscore.application.ports.input.prompts.get_prompt_version_port import (
    GetPromptVersionPort,
)
from evalscore.application.ports.input.prompts.list_prompt_versions_port import (
    ListPromptVersionsPort,
)
from evalscore.application.ports.input.prompts.list_prompts_port import ListPromptsPort
from evalscore.application.ports.input.prompts.update_prompt_port import UpdatePromptPort
from evalscore.application.ports.input.reliability.delete_result_annotation_port import (
    DeleteResultAnnotationPort,
)
from evalscore.application.ports.input.reliability.get_evaluation_calibration_port import (
    GetEvaluationCalibrationPort,
)
from evalscore.application.ports.input.reliability.get_evaluation_run_calibration_port import (
    GetEvaluationRunCalibrationPort,
)
from evalscore.application.ports.input.reliability.get_evaluation_run_reliability_port import (
    GetEvaluationRunReliabilityPort,
)
from evalscore.application.ports.input.reliability.get_result_annotation_port import (
    GetResultAnnotationPort,
)
from evalscore.application.ports.input.reliability.set_result_annotation_port import (
    SetResultAnnotationPort,
)
from evalscore.application.ports.input.traces.get_imported_trace_port import GetImportedTracePort
from evalscore.application.ports.input.traces.import_traces_port import ImportTracesPort
from evalscore.application.ports.input.traces.list_imported_traces_port import (
    ListImportedTracesPort,
)
from evalscore.application.ports.input.traces.schedule_trace_run_port import ScheduleTraceRunPort
from evalscore.application.services.prompt_resolution import PromptResolver
from evalscore.application.use_cases.catalog.get_target_profile_prompt_use_case import (
    GetTargetProfilePromptUseCase,
)
from evalscore.application.use_cases.catalog.list_judge_profile_models_use_case import (
    ListJudgeProfileModelsUseCase,
)
from evalscore.application.use_cases.catalog.list_judge_profiles_use_case import (
    ListJudgeProfilesUseCase,
)
from evalscore.application.use_cases.catalog.list_metrics_use_case import ListMetricsUseCase
from evalscore.application.use_cases.catalog.list_target_profile_models_use_case import (
    ListTargetProfileModelsUseCase,
)
from evalscore.application.use_cases.catalog.list_target_profile_prompts_use_case import (
    ListTargetProfilePromptsUseCase,
)
from evalscore.application.use_cases.catalog.list_target_profiles_use_case import (
    ListTargetProfilesUseCase,
)
from evalscore.application.use_cases.comparisons.compare_evaluation_run_use_case import (
    CompareEvaluationRunUseCase,
)
from evalscore.application.use_cases.comparisons.delete_evaluation_baseline_use_case import (
    DeleteEvaluationBaselineUseCase,
)
from evalscore.application.use_cases.comparisons.delete_gate_policy_use_case import (
    DeleteGatePolicyUseCase,
)
from evalscore.application.use_cases.comparisons.get_evaluation_baseline_use_case import (
    GetEvaluationBaselineUseCase,
)
from evalscore.application.use_cases.comparisons.get_evaluation_run_gate_use_case import (
    GetEvaluationRunGateUseCase,
)
from evalscore.application.use_cases.comparisons.get_gate_policy_use_case import (
    GetGatePolicyUseCase,
)
from evalscore.application.use_cases.comparisons.set_evaluation_baseline_use_case import (
    SetEvaluationBaselineUseCase,
)
from evalscore.application.use_cases.comparisons.set_gate_policy_use_case import (
    SetGatePolicyUseCase,
)
from evalscore.application.use_cases.evaluation_runs.cancel_evaluation_run_use_case import (
    CancelEvaluationRunUseCase,
)
from evalscore.application.use_cases.evaluation_runs.get_evaluation_result_trace_use_case import (  # noqa: E501
    GetEvaluationResultTraceUseCase,
)
from evalscore.application.use_cases.evaluation_runs.get_evaluation_run_use_case import (
    GetEvaluationRunUseCase,
)
from evalscore.application.use_cases.evaluation_runs.list_evaluation_case_runs_use_case import (
    ListEvaluationCaseRunsUseCase,
)
from evalscore.application.use_cases.evaluation_runs.list_evaluation_run_results_use_case import (
    ListEvaluationRunResultsUseCase,
)
from evalscore.application.use_cases.evaluation_runs.list_evaluation_runs_use_case import (
    ListEvaluationRunsUseCase,
)
from evalscore.application.use_cases.evaluation_runs.process_next_evaluation_run_use_case import (
    ProcessNextEvaluationRunUseCase,
)
from evalscore.application.use_cases.evaluation_runs.schedule_evaluation_case_run_use_case import (
    ScheduleEvaluationCaseRunUseCase,
)
from evalscore.application.use_cases.evaluation_runs.schedule_evaluation_run_use_case import (
    ScheduleEvaluationRunUseCase,
)
from evalscore.application.use_cases.evaluations.create_evaluation_case_use_case import (
    CreateEvaluationCaseUseCase,
)
from evalscore.application.use_cases.evaluations.create_evaluation_use_case import (
    CreateEvaluationUseCase,
)
from evalscore.application.use_cases.evaluations.export_evaluation_cases_use_case import (
    ExportEvaluationCasesUseCase,
)
from evalscore.application.use_cases.evaluations.get_evaluation_case_use_case import (
    GetEvaluationCaseUseCase,
)
from evalscore.application.use_cases.evaluations.get_evaluation_use_case import GetEvaluationUseCase
from evalscore.application.use_cases.evaluations.import_evaluation_cases_use_case import (
    ImportEvaluationCasesUseCase,
)
from evalscore.application.use_cases.evaluations.list_evaluation_cases_use_case import (
    ListEvaluationCasesUseCase,
)
from evalscore.application.use_cases.evaluations.list_evaluations_use_case import (
    ListEvaluationsUseCase,
)
from evalscore.application.use_cases.evaluations.update_evaluation_case_use_case import (
    UpdateEvaluationCaseUseCase,
)
from evalscore.application.use_cases.evaluations.update_evaluation_use_case import (
    UpdateEvaluationUseCase,
)
from evalscore.application.use_cases.experiments.create_experiment_use_case import (
    CreateExperimentUseCase,
)
from evalscore.application.use_cases.experiments.get_experiment_leaderboard_use_case import (
    GetExperimentLeaderboardUseCase,
)
from evalscore.application.use_cases.experiments.get_experiment_use_case import (
    GetExperimentUseCase,
)
from evalscore.application.use_cases.experiments.list_experiments_use_case import (
    ListExperimentsUseCase,
)
from evalscore.application.use_cases.experiments.process_next_experiment_arena_use_case import (
    ProcessNextExperimentArenaUseCase,
)
from evalscore.application.use_cases.health.get_readiness_use_case import GetReadinessUseCase
from evalscore.application.use_cases.optimizations.create_optimization_experiment_use_case import (
    CreateOptimizationExperimentUseCase,
)
from evalscore.application.use_cases.optimizations.create_prompt_optimization_use_case import (
    CreatePromptOptimizationUseCase,
)
from evalscore.application.use_cases.optimizations.get_prompt_optimization_use_case import (
    GetPromptOptimizationUseCase,
)
from evalscore.application.use_cases.optimizations.list_prompt_optimizations_use_case import (
    ListPromptOptimizationsUseCase,
)
from evalscore.application.use_cases.optimizations.process_next_prompt_optimization_use_case import (  # noqa: E501
    ProcessNextPromptOptimizationUseCase,
)
from evalscore.application.use_cases.prompts.create_prompt_use_case import CreatePromptUseCase
from evalscore.application.use_cases.prompts.create_prompt_version_use_case import (
    CreatePromptVersionUseCase,
)
from evalscore.application.use_cases.prompts.get_prompt_use_case import GetPromptUseCase
from evalscore.application.use_cases.prompts.get_prompt_version_use_case import (
    GetPromptVersionUseCase,
)
from evalscore.application.use_cases.prompts.list_prompt_versions_use_case import (
    ListPromptVersionsUseCase,
)
from evalscore.application.use_cases.prompts.list_prompts_use_case import ListPromptsUseCase
from evalscore.application.use_cases.prompts.update_prompt_use_case import UpdatePromptUseCase
from evalscore.application.use_cases.reliability.delete_result_annotation_use_case import (
    DeleteResultAnnotationUseCase,
)
from evalscore.application.use_cases.reliability.get_evaluation_calibration_use_case import (
    GetEvaluationCalibrationUseCase,
)
from evalscore.application.use_cases.reliability.get_evaluation_run_calibration_use_case import (
    GetEvaluationRunCalibrationUseCase,
)
from evalscore.application.use_cases.reliability.get_evaluation_run_reliability_use_case import (
    GetEvaluationRunReliabilityUseCase,
)
from evalscore.application.use_cases.reliability.get_result_annotation_use_case import (
    GetResultAnnotationUseCase,
)
from evalscore.application.use_cases.reliability.set_result_annotation_use_case import (
    SetResultAnnotationUseCase,
)
from evalscore.application.use_cases.traces.get_imported_trace_use_case import (
    GetImportedTraceUseCase,
)
from evalscore.application.use_cases.traces.import_traces_use_case import ImportTracesUseCase
from evalscore.application.use_cases.traces.list_imported_traces_use_case import (
    ListImportedTracesUseCase,
)
from evalscore.application.use_cases.traces.schedule_trace_run_use_case import (
    ScheduleTraceRunUseCase,
)


class EvaluationModule(Module):
    """Bind evaluation authoring and execution ports to their use cases."""

    def configure(self) -> None:
        self.bind(ImportTracesPort, to_class=ImportTracesUseCase)
        self.bind(GetImportedTracePort, to_class=GetImportedTraceUseCase)
        self.bind(ListImportedTracesPort, to_class=ListImportedTracesUseCase)
        self.bind(ScheduleTraceRunPort, to_class=ScheduleTraceRunUseCase)
        self.bind(GetEvaluationCalibrationPort, to_class=GetEvaluationCalibrationUseCase)
        self.bind(GetEvaluationRunReliabilityPort, to_class=GetEvaluationRunReliabilityUseCase)
        self.bind(GetEvaluationRunCalibrationPort, to_class=GetEvaluationRunCalibrationUseCase)
        self.bind(GetResultAnnotationPort, to_class=GetResultAnnotationUseCase)
        self.bind(DeleteResultAnnotationPort, to_class=DeleteResultAnnotationUseCase)
        self.bind(SetResultAnnotationPort, to_class=SetResultAnnotationUseCase)
        self.bind(CreateEvaluationPort, to_class=CreateEvaluationUseCase)
        self.bind(CreateEvaluationCasePort, to_class=CreateEvaluationCaseUseCase)
        self.bind(GetEvaluationPort, to_class=GetEvaluationUseCase)
        self.bind(ListEvaluationsPort, to_class=ListEvaluationsUseCase)
        self.bind(UpdateEvaluationPort, to_class=UpdateEvaluationUseCase)
        self.bind(GetEvaluationCasePort, to_class=GetEvaluationCaseUseCase)
        self.bind(ListEvaluationCasesPort, to_class=ListEvaluationCasesUseCase)
        self.bind(UpdateEvaluationCasePort, to_class=UpdateEvaluationCaseUseCase)
        self.bind(ImportEvaluationCasesPort, to_class=ImportEvaluationCasesUseCase)
        self.bind(ExportEvaluationCasesPort, to_class=ExportEvaluationCasesUseCase)
        self.bind(ScheduleEvaluationRunPort, to_class=ScheduleEvaluationRunUseCase)
        self.bind(ScheduleEvaluationCaseRunPort, to_class=ScheduleEvaluationCaseRunUseCase)
        self.bind(ProcessNextEvaluationRunPort, to_class=ProcessNextEvaluationRunUseCase)
        self.bind(GetEvaluationRunPort, to_class=GetEvaluationRunUseCase)
        self.bind(ListEvaluationRunsPort, to_class=ListEvaluationRunsUseCase)
        self.bind(ListEvaluationCaseRunsPort, to_class=ListEvaluationCaseRunsUseCase)
        self.bind(CancelEvaluationRunPort, to_class=CancelEvaluationRunUseCase)
        self.bind(ListEvaluationRunResultsPort, to_class=ListEvaluationRunResultsUseCase)
        self.bind(GetEvaluationResultTracePort, to_class=GetEvaluationResultTraceUseCase)


class CatalogModule(Module):
    """Bind catalog ports to their use cases."""

    def configure(self) -> None:
        self.bind(ListMetricsPort, to_class=ListMetricsUseCase)
        self.bind(ListJudgeProfilesPort, to_class=ListJudgeProfilesUseCase)
        self.bind(ListJudgeProfileModelsPort, to_class=ListJudgeProfileModelsUseCase)
        self.bind(ListTargetProfilesPort, to_class=ListTargetProfilesUseCase)
        self.bind(ListTargetProfileModelsPort, to_class=ListTargetProfileModelsUseCase)
        self.bind(ListTargetProfilePromptsPort, to_class=ListTargetProfilePromptsUseCase)
        self.bind(GetTargetProfilePromptPort, to_class=GetTargetProfilePromptUseCase)


class PromptModule(Module):
    """Bind prompt registry ports to their use cases and the prompt resolver."""

    def configure(self) -> None:
        self.bind(CreatePromptOptimizationPort, to_class=CreatePromptOptimizationUseCase)
        self.bind(GetPromptOptimizationPort, to_class=GetPromptOptimizationUseCase)
        self.bind(ListPromptOptimizationsPort, to_class=ListPromptOptimizationsUseCase)
        self.bind(ProcessNextPromptOptimizationPort, to_class=ProcessNextPromptOptimizationUseCase)
        self.bind(CreateOptimizationExperimentPort, to_class=CreateOptimizationExperimentUseCase)
        self.bind(PromptResolver)
        self.bind(CreatePromptPort, to_class=CreatePromptUseCase)
        self.bind(GetPromptPort, to_class=GetPromptUseCase)
        self.bind(ListPromptsPort, to_class=ListPromptsUseCase)
        self.bind(UpdatePromptPort, to_class=UpdatePromptUseCase)
        self.bind(CreatePromptVersionPort, to_class=CreatePromptVersionUseCase)
        self.bind(GetPromptVersionPort, to_class=GetPromptVersionUseCase)
        self.bind(ListPromptVersionsPort, to_class=ListPromptVersionsUseCase)


class ExperimentModule(Module):
    """Bind experiment input ports to their use cases."""

    def configure(self) -> None:
        self.bind(CreateExperimentPort, to_class=CreateExperimentUseCase)
        self.bind(GetExperimentPort, to_class=GetExperimentUseCase)
        self.bind(ListExperimentsPort, to_class=ListExperimentsUseCase)
        self.bind(GetExperimentLeaderboardPort, to_class=GetExperimentLeaderboardUseCase)
        self.bind(ProcessNextExperimentArenaPort, to_class=ProcessNextExperimentArenaUseCase)


class ComparisonModule(Module):
    """Bind comparison, baseline and gate input ports to their use cases."""

    def configure(self) -> None:
        self.bind(CompareEvaluationRunPort, to_class=CompareEvaluationRunUseCase)
        self.bind(DeleteEvaluationBaselinePort, to_class=DeleteEvaluationBaselineUseCase)
        self.bind(DeleteGatePolicyPort, to_class=DeleteGatePolicyUseCase)
        self.bind(GetEvaluationBaselinePort, to_class=GetEvaluationBaselineUseCase)
        self.bind(GetEvaluationRunGatePort, to_class=GetEvaluationRunGateUseCase)
        self.bind(GetGatePolicyPort, to_class=GetGatePolicyUseCase)
        self.bind(SetEvaluationBaselinePort, to_class=SetEvaluationBaselineUseCase)
        self.bind(SetGatePolicyPort, to_class=SetGatePolicyUseCase)


class DomainModule(Module):
    """Root module for Evalscore's domain/application behaviour."""

    def configure(self) -> None:
        self.install(EvaluationModule)
        self.install(CatalogModule)
        self.install(PromptModule)
        self.install(ExperimentModule)
        self.install(ComparisonModule)
        self.bind(GetReadinessPort, to_class=GetReadinessUseCase)
