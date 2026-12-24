from dataclasses import replace

import pytest
from avh_evalscore_server.models.create_evaluation_request import CreateEvaluationRequest

from evalscore.application.ports.input.evaluations.create_evaluation_port import (
    CreateEvaluationPort,
)
from evalscore.application.ports.input.evaluations.list_evaluation_cases_port import (
    ListEvaluationCasesPort,
)
from evalscore.application.ports.input.evaluations.list_evaluations_port import ListEvaluationsPort
from evalscore.application.queries.evaluations import (
    EvaluationCasePage,
    EvaluationCaseSortBy,
    EvaluationPage,
    EvaluationSortBy,
    ListEvaluationCasesQuery,
    ListEvaluationsQuery,
)
from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.evaluations.evaluation import (
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCaseKind
from evalscore.infrastructure.adapters.input.rest.evaluations.evaluations_controller import (
    EvaluationsController,
)
from tests.mothers.rest import (
    EVALUATION_ID,
    _evaluation,
    _install_injector,
    _UseCase,
)


class TestEvaluationsController:
    @pytest.mark.parametrize(
        ("order", "sort_by", "name", "target_kind", "expected"),
        [
            (None, None, None, None, ListEvaluationsQuery(2, 3)),
            (
                "ASC",
                "NAME",
                "quality",
                "HTTP",
                ListEvaluationsQuery(
                    2, 3, EvaluationSortBy.NAME, SortOrder.ASC, "quality", TargetKind.HTTP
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
    async def test_when_definitions_are_listed_expect_typed_query(
        self,
        monkeypatch,
        order,
        sort_by,
        name,
        target_kind,
        expected,
        pagination,
        expected_pagination,
    ) -> None:
        expected = replace(expected, offset=expected_pagination[0], limit=expected_pagination[1])
        listing = _UseCase(EvaluationPage((), 2, 3, 0))
        _install_injector(monkeypatch, {ListEvaluationsPort: listing})
        controller = EvaluationsController()

        await controller.list_evaluations(*pagination, order, sort_by, name, target_kind)

        listing.execute.assert_awaited_once_with(expected)

    @pytest.mark.parametrize(
        ("order", "sort_by", "kind", "expected"),
        [
            (None, None, None, ListEvaluationCasesQuery(EVALUATION_ID, 2, 3)),
            (
                "ASC",
                "UPDATED_AT",
                "TRAJECTORY",
                ListEvaluationCasesQuery(
                    EVALUATION_ID,
                    2,
                    3,
                    EvaluationCaseSortBy.UPDATED_AT,
                    SortOrder.ASC,
                    EvaluationCaseKind.TRAJECTORY,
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
    async def test_when_cases_are_listed_expect_owned_typed_query(
        self,
        monkeypatch,
        order,
        sort_by,
        kind,
        expected,
        pagination,
        expected_pagination,
    ) -> None:
        expected = replace(expected, offset=expected_pagination[0], limit=expected_pagination[1])
        listing = _UseCase(EvaluationCasePage((), 2, 3, 0))
        _install_injector(monkeypatch, {ListEvaluationCasesPort: listing})
        controller = EvaluationsController()

        await controller.list_evaluation_cases(EVALUATION_ID, *pagination, order, sort_by, kind)

        listing.execute.assert_awaited_once_with(expected)

    async def test_when_generated_request_is_received_expect_create_use_case_and_api_model(
        self, monkeypatch
    ) -> None:
        create = _UseCase(_evaluation())
        _install_injector(monkeypatch, {CreateEvaluationPort: create})
        controller = EvaluationsController()
        request = CreateEvaluationRequest.from_dict(
            {
                "name": "Quality",
                "target": {
                    "kind": "LITELLM",
                    "profile": "target",
                    "model": "gemini-3.5-flash",
                },
                "scorecard": {
                    "judge": {"profile": "judge", "model": "openai/gpt-4.1-mini"},
                    "metrics": [
                        {
                            "id": "accuracy",
                            "kind": "G_EVAL",
                            "threshold": 0.8,
                            "weight": 1,
                            "params": {"criteria": "The response is accurate."},
                        }
                    ],
                },
            }
        )

        response = await controller.create_evaluation(request)

        command = create.execute.await_args.args[0]
        assert command.target.model == "gemini-3.5-flash"
        assert command.scorecard.metrics[0].params == {"criteria": "The response is accurate."}
        assert response.to_dict()["id"] == EVALUATION_ID
