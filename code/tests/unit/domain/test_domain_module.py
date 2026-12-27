import pytest
from opyoid import Injector

from evalscore.application.ports.input.catalog.get_target_profile_prompt_port import (
    GetTargetProfilePromptPort,
)
from evalscore.application.ports.input.catalog.list_target_profile_prompts_port import (
    ListTargetProfilePromptsPort,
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
from evalscore.application.ports.input.evaluations.get_evaluation_case_port import (
    GetEvaluationCasePort,
)
from evalscore.application.ports.input.evaluations.get_evaluation_port import GetEvaluationPort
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
from evalscore.application.ports.input.experiments.get_experiment_port import (
    GetExperimentPort,
)
from evalscore.application.ports.input.experiments.list_experiments_port import (
    ListExperimentsPort,
)
from evalscore.application.ports.input.experiments.process_next_experiment_arena_port import (
    ProcessNextExperimentArenaPort,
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
from evalscore.application.use_cases.catalog.get_target_profile_prompt_use_case import (
    GetTargetProfilePromptUseCase,
)
from evalscore.application.use_cases.catalog.list_target_profile_prompts_use_case import (
    ListTargetProfilePromptsUseCase,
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
from evalscore.application.use_cases.evaluations.get_evaluation_case_use_case import (
    GetEvaluationCaseUseCase,
)
from evalscore.application.use_cases.evaluations.get_evaluation_use_case import GetEvaluationUseCase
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


class TestDomainModule:
    @pytest.mark.parametrize(
        ("port", "implementation"),
        [
            (CompareEvaluationRunPort, CompareEvaluationRunUseCase),
            (DeleteEvaluationBaselinePort, DeleteEvaluationBaselineUseCase),
            (DeleteGatePolicyPort, DeleteGatePolicyUseCase),
            (GetEvaluationBaselinePort, GetEvaluationBaselineUseCase),
            (GetEvaluationRunGatePort, GetEvaluationRunGateUseCase),
            (GetGatePolicyPort, GetGatePolicyUseCase),
            (SetEvaluationBaselinePort, SetEvaluationBaselineUseCase),
            (SetGatePolicyPort, SetGatePolicyUseCase),
            (CreateExperimentPort, CreateExperimentUseCase),
            (GetExperimentPort, GetExperimentUseCase),
            (ListExperimentsPort, ListExperimentsUseCase),
            (GetExperimentLeaderboardPort, GetExperimentLeaderboardUseCase),
            (ProcessNextExperimentArenaPort, ProcessNextExperimentArenaUseCase),
            (CreateEvaluationPort, CreateEvaluationUseCase),
            (CreateEvaluationCasePort, CreateEvaluationCaseUseCase),
            (GetEvaluationPort, GetEvaluationUseCase),
            (ListEvaluationsPort, ListEvaluationsUseCase),
            (UpdateEvaluationPort, UpdateEvaluationUseCase),
            (GetEvaluationCasePort, GetEvaluationCaseUseCase),
            (ListEvaluationCasesPort, ListEvaluationCasesUseCase),
            (UpdateEvaluationCasePort, UpdateEvaluationCaseUseCase),
            (ScheduleEvaluationRunPort, ScheduleEvaluationRunUseCase),
            (ScheduleEvaluationCaseRunPort, ScheduleEvaluationCaseRunUseCase),
            (ProcessNextEvaluationRunPort, ProcessNextEvaluationRunUseCase),
            (GetEvaluationRunPort, GetEvaluationRunUseCase),
            (ListEvaluationRunsPort, ListEvaluationRunsUseCase),
            (ListEvaluationCaseRunsPort, ListEvaluationCaseRunsUseCase),
            (CancelEvaluationRunPort, CancelEvaluationRunUseCase),
            (ListEvaluationRunResultsPort, ListEvaluationRunResultsUseCase),
            (CreatePromptPort, CreatePromptUseCase),
            (GetPromptPort, GetPromptUseCase),
            (ListPromptsPort, ListPromptsUseCase),
            (UpdatePromptPort, UpdatePromptUseCase),
            (CreatePromptVersionPort, CreatePromptVersionUseCase),
            (GetPromptVersionPort, GetPromptVersionUseCase),
            (ListPromptVersionsPort, ListPromptVersionsUseCase),
            (ListTargetProfilePromptsPort, ListTargetProfilePromptsUseCase),
            (GetTargetProfilePromptPort, GetTargetProfilePromptUseCase),
        ],
        ids=lambda value: value.__name__,
    )
    async def test_when_inbound_port_is_requested_expect_resolvable_use_case(
        self, configured_injector: Injector, port: type, implementation: type
    ) -> None:
        instance = configured_injector.inject(port)

        assert isinstance(instance, implementation)
