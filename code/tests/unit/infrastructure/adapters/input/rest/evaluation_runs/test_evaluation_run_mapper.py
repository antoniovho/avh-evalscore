from datetime import UTC, datetime
from enum import Enum
from uuid import UUID

import pytest
from avh_evalscore_server.models.evaluation_result_sort_by import (
    EvaluationResultSortBy as ApiEvaluationResultSortBy,
)
from avh_evalscore_server.models.evaluation_run_sort_by import (
    EvaluationRunSortBy as ApiEvaluationRunSortBy,
)
from avh_evalscore_server.models.evaluation_run_status import (
    EvaluationRunStatus as ApiEvaluationRunStatus,
)
from avh_evalscore_server.models.sort_order import SortOrder as ApiSortOrder

from evalscore.application.queries.evaluation_runs import (
    EvaluationResultSortBy,
    EvaluationRunSortBy,
    ListEvaluationCaseRunsQuery,
    ListEvaluationRunResultsQuery,
    ListEvaluationRunsQuery,
)
from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.infrastructure.adapters.input.rest.evaluation_runs.evaluation_run_mapper import (
    EvaluationRunRestMapper,
)
from tests.mothers.evaluations import RUN_ID, a_result

EVALUATION_ID = UUID("00000000-0000-0000-0000-000000000001")
CASE_ID = UUID("00000000-0000-0000-0000-000000000002")
NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


class TestEvaluationRunRestMapper:
    @pytest.mark.parametrize(
        ("mapper", "identifiers", "filters", "expected"),
        [
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_runs_query,
                (EVALUATION_ID,),
                {"status": None},
                ListEvaluationRunsQuery(EVALUATION_ID, 0, 20),
                id="evaluation-runs",
            ),
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_case_runs_query,
                (EVALUATION_ID, CASE_ID),
                {"status": None},
                ListEvaluationCaseRunsQuery(EVALUATION_ID, CASE_ID, 0, 20),
                id="evaluation-case-runs",
            ),
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_run_results_query,
                (RUN_ID,),
                {"passed": None, "case_id": None, "min_score": None, "max_score": None},
                ListEvaluationRunResultsQuery(RUN_ID, 0, 20),
                id="evaluation-run-results",
            ),
        ],
    )
    def test_when_list_parameters_are_omitted_expect_contract_defaults(
        self, mapper, identifiers, filters, expected
    ) -> None:
        query = mapper(*identifiers, offset=None, limit=None, order=None, sort_by=None, **filters)
        assert query == expected
        assert query.order is SortOrder.DESC
        assert query.sort_by is expected.sort_by

    @pytest.mark.parametrize(
        ("mapper", "identifiers", "sort_by", "filters", "expected"),
        [
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_runs_query,
                (EVALUATION_ID,),
                ApiEvaluationRunSortBy.FINISHED_AT,
                {"status": ApiEvaluationRunStatus.COMPLETED},
                ListEvaluationRunsQuery(
                    EVALUATION_ID,
                    4,
                    5,
                    EvaluationRunSortBy.FINISHED_AT,
                    SortOrder.ASC,
                    EvaluationRunStatus.COMPLETED,
                ),
                id="evaluation-runs",
            ),
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_case_runs_query,
                (EVALUATION_ID, CASE_ID),
                ApiEvaluationRunSortBy.STARTED_AT,
                {"status": ApiEvaluationRunStatus.RUNNING},
                ListEvaluationCaseRunsQuery(
                    EVALUATION_ID,
                    CASE_ID,
                    4,
                    5,
                    EvaluationRunSortBy.STARTED_AT,
                    SortOrder.ASC,
                    EvaluationRunStatus.RUNNING,
                ),
                id="evaluation-case-runs",
            ),
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_run_results_query,
                (RUN_ID,),
                ApiEvaluationResultSortBy.SCORE,
                {"passed": False, "case_id": CASE_ID, "min_score": 0.0, "max_score": 0.8},
                ListEvaluationRunResultsQuery(
                    RUN_ID,
                    4,
                    5,
                    EvaluationResultSortBy.SCORE,
                    SortOrder.ASC,
                    False,
                    CASE_ID,
                    0.0,
                    0.8,
                ),
                id="evaluation-run-results",
            ),
        ],
    )
    def test_when_list_parameters_use_api_enums_expect_typed_filters(
        self, mapper, identifiers, sort_by, filters, expected
    ) -> None:
        query = mapper(
            *identifiers, offset=4, limit=5, order=ApiSortOrder.ASC, sort_by=sort_by, **filters
        )
        assert query == expected
        assert query.order is SortOrder.ASC
        assert query.sort_by is expected.sort_by
        for field, value in filters.items():
            if isinstance(value, Enum):
                assert getattr(query, field) is getattr(expected, field)

    def test_when_judge_trace_is_mapped_expect_prompt_response_and_metadata_preserved(self) -> None:
        result = a_result()
        response = EvaluationRunRestMapper.to_evaluation_result(result)
        assert response.judge_trace is not None
        step = response.judge_trace.steps[0]
        assert step.kind == "MODEL"
        assert step.input == '{"prompt": "Judge the answer"}'
        assert step.output == '{"score": 1}'
        assert step.metadata == {"role": "judge"}
        assert "judgeTrace" in response.to_dict()
