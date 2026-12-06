import pytest
from opyoid import Injector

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


class TestDomainModule:
    @pytest.mark.parametrize(
        ("port", "implementation"),
        [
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
        ],
        ids=lambda value: value.__name__,
    )
    async def test_when_inbound_port_is_requested_expect_resolvable_use_case(
        self, configured_injector: Injector, port: type, implementation: type
    ) -> None:
        instance = configured_injector.inject(port)

        assert isinstance(instance, implementation)
