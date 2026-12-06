import pytest
from pytest_mock import MockerFixture

from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.queries.evaluation_runs import (
    EvaluationRunPage,
    EvaluationRunSortBy,
    ListEvaluationCaseRunsQuery,
    ListEvaluationRunsQuery,
)
from evalscore.application.queries.evaluations import (
    EvaluationCasePage,
    EvaluationPage,
    ListEvaluationCasesQuery,
    ListEvaluationsQuery,
)
from evalscore.application.queries.pagination import SortOrder
from evalscore.application.use_cases.evaluation_runs.list_evaluation_case_runs_use_case import (
    ListEvaluationCaseRunsUseCase,
)
from evalscore.application.use_cases.evaluation_runs.list_evaluation_runs_use_case import (
    ListEvaluationRunsUseCase,
)
from evalscore.application.use_cases.evaluations.list_evaluation_cases_use_case import (
    ListEvaluationCasesUseCase,
)
from evalscore.application.use_cases.evaluations.list_evaluations_use_case import (
    ListEvaluationsUseCase,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCaseKind
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from tests.mothers.evaluations import (
    CASE_ID,
    EVALUATION_ID,
    a_run,
    a_trajectory_case,
    an_evaluation,
)


class TestListingQueries:
    async def test_when_evaluations_are_listed_expect_query_delegated_and_page_preserved(
        self, mocker: MockerFixture
    ) -> None:
        repository = mocker.Mock(spec=EvaluationRepositoryPort)
        query = ListEvaluationsQuery(offset=2, limit=1, name="SUPPORT", target_kind=TargetKind.HTTP)
        expected = EvaluationPage(data=(an_evaluation(),), offset=2, limit=1, total=8)
        repository.find_page.return_value = expected

        page = await ListEvaluationsUseCase(repository).execute(query)

        assert page is expected
        repository.find_page.assert_awaited_once_with(query)

    async def test_when_cases_are_listed_expect_owner_checked_before_delegating(
        self, mocker: MockerFixture
    ) -> None:
        repository = mocker.Mock(spec=EvaluationRepositoryPort)
        repository.find_by_id.return_value = an_evaluation()
        query = ListEvaluationCasesQuery(
            evaluation_id=EVALUATION_ID, offset=2, limit=1, kind=EvaluationCaseKind.TRAJECTORY
        )
        expected = EvaluationCasePage(data=(a_trajectory_case(),), offset=2, limit=1, total=8)
        repository.find_cases_page.return_value = expected

        page = await ListEvaluationCasesUseCase(repository).execute(query)

        assert page is expected
        repository.find_by_id.assert_awaited_once_with(EVALUATION_ID)
        repository.find_cases_page.assert_awaited_once_with(query)

    @pytest.mark.parametrize("by_case", [False, True], ids=["suite-runs", "case-runs"])
    async def test_when_runs_are_listed_expect_query_delegated_and_page_preserved(
        self, mocker: MockerFixture, by_case: bool
    ) -> None:
        evaluations = mocker.Mock(spec=EvaluationRepositoryPort)
        evaluations.find_by_id.return_value = an_evaluation()
        evaluations.find_case_by_id.return_value = a_trajectory_case()
        runs = mocker.Mock(spec=run_repository_port.EvaluationRunRepositoryPort)
        if by_case:
            query = ListEvaluationCaseRunsQuery(
                evaluation_id=EVALUATION_ID, case_id=CASE_ID, offset=2, limit=1
            )
            action = ListEvaluationCaseRunsUseCase(evaluations, runs).execute(query)
        else:
            query = ListEvaluationRunsQuery(
                evaluation_id=EVALUATION_ID,
                offset=2,
                limit=1,
                status=EvaluationRunStatus.COMPLETED,
                sort_by=EvaluationRunSortBy.STATUS,
                order=SortOrder.ASC,
            )
            action = ListEvaluationRunsUseCase(evaluations, runs).execute(query)
        expected = EvaluationRunPage(data=(a_run(),), offset=2, limit=1, total=8)
        runs.find_page.return_value = expected

        page = await action

        assert page is expected
        runs.find_page.assert_awaited_once_with(query)
        if by_case:
            evaluations.find_case_by_id.assert_awaited_once_with(EVALUATION_ID, CASE_ID)
        else:
            evaluations.find_by_id.assert_awaited_once_with(EVALUATION_ID)

    @pytest.mark.parametrize("listing", ["cases", "runs", "case-runs"])
    async def test_when_owner_is_missing_expect_not_found_without_querying_page(
        self, mocker: MockerFixture, listing: str
    ) -> None:
        evaluations = mocker.Mock(spec=EvaluationRepositoryPort)
        evaluations.find_by_id.return_value = None
        evaluations.find_case_by_id.return_value = None
        runs = mocker.Mock(spec=run_repository_port.EvaluationRunRepositoryPort)
        if listing == "cases":
            action = ListEvaluationCasesUseCase(evaluations).execute(
                ListEvaluationCasesQuery(evaluation_id=EVALUATION_ID, offset=0, limit=20)
            )
        elif listing == "runs":
            action = ListEvaluationRunsUseCase(evaluations, runs).execute(
                ListEvaluationRunsQuery(evaluation_id=EVALUATION_ID, offset=0, limit=20)
            )
        else:
            action = ListEvaluationCaseRunsUseCase(evaluations, runs).execute(
                ListEvaluationCaseRunsQuery(
                    evaluation_id=EVALUATION_ID, case_id=CASE_ID, offset=0, limit=20
                )
            )

        message = (
            f"evaluation case '{CASE_ID}' was not found in evaluation '{EVALUATION_ID}'."
            if listing == "case-runs"
            else f"evaluation '{EVALUATION_ID}' was not found"
        )

        with pytest.raises(EntityNotFoundError) as raised:
            await action

        assert str(raised.value) == message
        evaluations.find_cases_page.assert_not_awaited()
        runs.find_page.assert_not_awaited()
