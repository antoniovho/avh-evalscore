from dataclasses import replace

import pytest

from evalscore.application.ports.input.evaluation_runs.cancel_evaluation_run_port import (
    CancelEvaluationRunPort,
)
from evalscore.application.ports.input.evaluation_runs.get_evaluation_result_trace_port import (
    GetEvaluationResultTracePort,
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
from evalscore.application.queries.evaluation_runs import (
    EvaluationResultPage,
    EvaluationResultSortBy,
    EvaluationRunPage,
    EvaluationRunSortBy,
    ListEvaluationCaseRunsQuery,
    ListEvaluationRunResultsQuery,
    ListEvaluationRunsQuery,
)
from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResultStatus
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.infrastructure.adapters.input.rest.evaluation_runs import evaluation_runs_controller
from tests.mothers.evaluations import RESULT_ID, a_result
from tests.mothers.rest import (
    CASE_ID,
    EVALUATION_ID,
    RUN_ID,
    _install_injector,
    _run,
    _UseCase,
)


class TestEvaluationRunsController:
    @pytest.mark.parametrize(
        ("order", "sort_by", "status", "expected"),
        [
            (None, None, None, ListEvaluationRunsQuery(EVALUATION_ID, 2, 3)),
            (
                "ASC",
                "FINISHED_AT",
                "CANCELLED",
                ListEvaluationRunsQuery(
                    EVALUATION_ID,
                    2,
                    3,
                    EvaluationRunSortBy.FINISHED_AT,
                    SortOrder.ASC,
                    EvaluationRunStatus.CANCELLED,
                ),
            ),
        ],
        ids=["defaults", "all-filters"],
    )
    @pytest.mark.parametrize(
        ("pagination", "expected_pagination"),
        [((2, 3), (2, 3)), ((None, None), (0, 20))],
        ids=["explicit-pagination", "optional-pagination"],
    )
    async def test_when_runs_are_listed_expect_owned_typed_query(
        self,
        monkeypatch,
        order,
        sort_by,
        status,
        expected,
        pagination,
        expected_pagination,
    ) -> None:
        expected = replace(expected, offset=expected_pagination[0], limit=expected_pagination[1])
        listing = _UseCase(EvaluationRunPage((), 2, 3, 0))
        _install_injector(monkeypatch, {ListEvaluationRunsPort: listing})
        controller = evaluation_runs_controller.EvaluationRunsController()

        await controller.list_evaluation_runs(EVALUATION_ID, *pagination, order, sort_by, status)

        listing.execute.assert_awaited_once_with(expected)

    @pytest.mark.parametrize(
        ("order", "sort_by", "status", "expected"),
        [
            (None, None, None, ListEvaluationCaseRunsQuery(EVALUATION_ID, CASE_ID, 2, 3)),
            (
                "ASC",
                "STARTED_AT",
                "RUNNING",
                ListEvaluationCaseRunsQuery(
                    EVALUATION_ID,
                    CASE_ID,
                    2,
                    3,
                    EvaluationRunSortBy.STARTED_AT,
                    SortOrder.ASC,
                    EvaluationRunStatus.RUNNING,
                ),
            ),
        ],
        ids=["defaults", "all-filters"],
    )
    @pytest.mark.parametrize(
        ("pagination", "expected_pagination"),
        [((2, 3), (2, 3)), ((None, None), (0, 20))],
        ids=["explicit-pagination", "optional-pagination"],
    )
    async def test_when_case_runs_are_listed_expect_both_identifiers_in_query(
        self,
        monkeypatch,
        order,
        sort_by,
        status,
        expected,
        pagination,
        expected_pagination,
    ) -> None:
        expected = replace(expected, offset=expected_pagination[0], limit=expected_pagination[1])
        listing = _UseCase(EvaluationRunPage((), 2, 3, 0))
        _install_injector(monkeypatch, {ListEvaluationCaseRunsPort: listing})
        controller = evaluation_runs_controller.EvaluationRunsController()

        await controller.list_evaluation_case_runs(
            EVALUATION_ID, CASE_ID, *pagination, order, sort_by, status
        )

        listing.execute.assert_awaited_once_with(expected)

    @pytest.mark.parametrize(
        ("order", "sort_by", "passed", "status", "case_id", "min_score", "max_score", "expected"),
        [
            (
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                ListEvaluationRunResultsQuery(RUN_ID, 2, 3),
            ),
            (
                "ASC",
                "SCORE",
                False,
                "FAILED",
                CASE_ID,
                0.0,
                0.8,
                ListEvaluationRunResultsQuery(
                    RUN_ID,
                    2,
                    3,
                    EvaluationResultSortBy.SCORE,
                    SortOrder.ASC,
                    passed=False,
                    status=EvaluationResultStatus.FAILED,
                    case_id=CASE_ID,
                    min_score=0.0,
                    max_score=0.8,
                ),
            ),
        ],
        ids=["defaults", "false-and-zero-filters"],
    )
    @pytest.mark.parametrize(
        ("pagination", "expected_pagination"),
        [((2, 3), (2, 3)), ((None, None), (0, 20))],
        ids=["explicit-pagination", "optional-pagination"],
    )
    async def test_when_results_are_listed_expect_filters_preserved_in_typed_query(
        self,
        monkeypatch,
        order,
        sort_by,
        passed,
        status,
        case_id,
        min_score,
        max_score,
        expected,
        pagination,
        expected_pagination,
    ) -> None:
        expected = replace(expected, offset=expected_pagination[0], limit=expected_pagination[1])
        listing = _UseCase(EvaluationResultPage((), 2, 3, 0))
        _install_injector(monkeypatch, {ListEvaluationRunResultsPort: listing})
        controller = evaluation_runs_controller.EvaluationRunsController()

        await controller.list_evaluation_run_results(
            RUN_ID, *pagination, order, sort_by, passed, status, case_id, min_score, max_score
        )

        listing.execute.assert_awaited_once_with(expected)

    async def test_when_run_is_cancelled_expect_cancel_port_and_api_model(
        self, monkeypatch
    ) -> None:
        cancel = _UseCase(_run())
        _install_injector(monkeypatch, {CancelEvaluationRunPort: cancel})
        controller = evaluation_runs_controller.EvaluationRunsController()

        response = await controller.cancel_evaluation_run(RUN_ID)

        cancel.execute.assert_awaited_once_with(RUN_ID)
        assert response.to_dict()["status"] == "CANCELLED"

    async def test_when_result_trace_is_requested_expect_port_and_complete_trace(
        self, monkeypatch
    ) -> None:
        result = replace(a_result(), output="x" * 60_000)
        trace = _UseCase(result)
        _install_injector(monkeypatch, {GetEvaluationResultTracePort: trace})
        controller = evaluation_runs_controller.EvaluationRunsController()

        response = await controller.get_evaluation_run_result_trace(RUN_ID, RESULT_ID)

        trace.execute.assert_awaited_once_with(RUN_ID, RESULT_ID)
        assert response.to_dict()["output"] == "x" * 60_000
