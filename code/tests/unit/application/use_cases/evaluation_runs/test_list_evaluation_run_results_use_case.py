import pytest
from pytest_mock import MockerFixture

from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.queries.evaluation_runs import (
    EvaluationResultPage,
    EvaluationResultSortBy,
    ListEvaluationRunResultsQuery,
)
from evalscore.application.queries.pagination import SortOrder
from evalscore.application.use_cases.evaluation_runs.list_evaluation_run_results_use_case import (
    ListEvaluationRunResultsUseCase,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from tests.mothers.application import InMemoryEvaluationRunRepository
from tests.mothers.evaluations import CASE_ID, RUN_ID, a_result, a_run


class TestListEvaluationRunResultsUseCase:
    @pytest.mark.parametrize(
        ("minimum", "maximum"),
        [(0.2, 0.8), (0.5, 0.5), (0, 0), (0.2, None), (None, 0.8), (None, None)],
        ids=["range", "equal", "zero", "minimum-only", "maximum-only", "unbounded"],
    )
    async def test_when_query_has_filters_expect_repository_page_returned_unchanged(
        self, mocker: MockerFixture, minimum: float | None, maximum: float | None
    ) -> None:
        repository = mocker.Mock(spec=run_repository_port.EvaluationRunRepositoryPort)
        repository.find_by_id.return_value = a_run()
        query = ListEvaluationRunResultsQuery(
            run_id=RUN_ID,
            offset=1,
            limit=1,
            sort_by=EvaluationResultSortBy.SCORE,
            order=SortOrder.ASC,
            passed=False,
            case_id=CASE_ID,
            min_score=minimum,
            max_score=maximum,
        )
        expected = EvaluationResultPage(data=(a_result(),), offset=1, limit=1, total=3)
        repository.find_results_page.return_value = expected

        page = await ListEvaluationRunResultsUseCase(repository).execute(query)

        assert page is expected
        repository.find_results_page.assert_awaited_once_with(query)

    @pytest.mark.parametrize(
        ("run_exists", "error", "message"),
        [
            (True, ValidationError, "min_score cannot be greater than max_score"),
            (False, EntityNotFoundError, f"evaluation run '{RUN_ID}' was not found"),
        ],
        ids=["invalid-bounds", "missing-run-takes-precedence"],
    )
    async def test_when_score_bounds_are_invalid_expect_existing_error_precedence(
        self, mocker: MockerFixture, run_exists, error, message
    ) -> None:
        repository = InMemoryEvaluationRunRepository()
        if run_exists:
            await repository.save(a_run())
        query = ListEvaluationRunResultsQuery(
            run_id=RUN_ID, offset=0, limit=20, min_score=0.8, max_score=0.2
        )
        find_page = mocker.spy(repository, "find_results_page")
        use_case = ListEvaluationRunResultsUseCase(repository)

        with pytest.raises(error, match=message) as raised:
            await use_case.execute(query)

        assert str(raised.value) == message
        find_page.assert_not_awaited()
