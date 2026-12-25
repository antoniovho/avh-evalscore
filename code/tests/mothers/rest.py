from datetime import UTC, datetime
from unittest.mock import AsyncMock
from uuid import UUID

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
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetConfiguration,
    TargetKind,
)
from tests.mothers.evaluations import a_scorecard

NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


EVALUATION_ID = UUID("00000000-0000-0000-0000-000000000001")


RUN_ID = UUID("00000000-0000-0000-0000-000000000002")


CASE_ID = UUID("00000000-0000-0000-0000-000000000003")


def _install_injector(monkeypatch, overrides: dict[object, object]) -> None:
    ports = (
        CreateEvaluationPort,
        GetEvaluationPort,
        ListEvaluationsPort,
        UpdateEvaluationPort,
        CreateEvaluationCasePort,
        GetEvaluationCasePort,
        ListEvaluationCasesPort,
        UpdateEvaluationCasePort,
        ImportEvaluationCasesPort,
        ExportEvaluationCasesPort,
        ListEvaluationCaseRunsPort,
        ScheduleEvaluationCaseRunPort,
        ListEvaluationRunsPort,
        ScheduleEvaluationRunPort,
        GetEvaluationRunPort,
        ListEvaluationRunResultsPort,
        GetEvaluationResultTracePort,
        CancelEvaluationRunPort,
    )
    bindings = {port: overrides.get(port, _UseCase()) for port in ports}

    class Injector:
        def inject(self, port):
            return bindings[port]

    injector = Injector()
    monkeypatch.setattr(
        "evalscore.infrastructure.adapters.input.rest.evaluations.evaluations_controller.get_injector",
        lambda: injector,
    )
    monkeypatch.setattr(
        "evalscore.infrastructure.adapters.input.rest.evaluation_runs.evaluation_runs_controller.get_injector",
        lambda: injector,
    )


class _UseCase:
    def __init__(self, return_value=None) -> None:
        self.execute = AsyncMock(return_value=return_value)


def _evaluation() -> Evaluation:
    return Evaluation(
        identifier=EVALUATION_ID,
        name="Quality",
        description=None,
        target=TargetConfiguration(
            kind=TargetKind.LITELLM,
            profile="target",
            model="gemini-3.5-flash",
        ),
        scorecard=a_scorecard(),
        repetitions=1,
        concurrency=1,
        created_at=NOW,
        updated_at=NOW,
    )


def _run() -> EvaluationRun:
    return EvaluationRun(
        identifier=RUN_ID,
        evaluation_id=EVALUATION_ID,
        snapshot=_evaluation(),
        status=EvaluationRunStatus.CANCELLED,
        created_at=NOW,
        finished_at=NOW,
    )
