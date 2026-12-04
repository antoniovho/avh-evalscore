from dataclasses import replace
from datetime import UTC, datetime
from enum import Enum
from uuid import UUID

import pytest
from avh_evalscore_server.models.create_evaluation_case_request import CreateEvaluationCaseRequest
from avh_evalscore_server.models.create_evaluation_request import CreateEvaluationRequest
from avh_evalscore_server.models.evaluation_case_kind import (
    EvaluationCaseKind as ApiEvaluationCaseKind,
)
from avh_evalscore_server.models.evaluation_case_sort_by import (
    EvaluationCaseSortBy as ApiEvaluationCaseSortBy,
)
from avh_evalscore_server.models.evaluation_sort_by import EvaluationSortBy as ApiEvaluationSortBy
from avh_evalscore_server.models.sort_order import SortOrder as ApiSortOrder
from avh_evalscore_server.models.target_kind import TargetKind as ApiTargetKind
from avh_evalscore_server.models.update_evaluation_request import UpdateEvaluationRequest

from evalscore.application.commands.evaluations import CreateEvaluationCommand
from evalscore.application.queries.evaluations import (
    EvaluationCaseSortBy,
    EvaluationSortBy,
    ListEvaluationCasesQuery,
    ListEvaluationsQuery,
)
from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.evaluations.evaluation import (
    DeepEvalMetricKind,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase, EvaluationCaseKind
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.evaluation_trace import TraceStepKind
from evalscore.infrastructure.adapters.input.rest.evaluations.evaluation_mapper import (
    EvaluationRestMapper,
)
from tests.mothers.evaluations import an_evaluation

EVALUATION_ID = UUID("00000000-0000-0000-0000-000000000001")
CASE_ID = UUID("00000000-0000-0000-0000-000000000002")
NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


class TestEvaluationRestMapper:
    @pytest.mark.parametrize(
        ("mapper", "identifiers", "filters", "expected"),
        [
            pytest.param(
                EvaluationRestMapper.to_list_evaluations_query,
                (),
                {"name": None, "target_kind": None},
                ListEvaluationsQuery(0, 20),
                id="evaluations",
            ),
            pytest.param(
                EvaluationRestMapper.to_list_evaluation_cases_query,
                (EVALUATION_ID,),
                {"kind": None},
                ListEvaluationCasesQuery(EVALUATION_ID, 0, 20),
                id="evaluation-cases",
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
                EvaluationRestMapper.to_list_evaluations_query,
                (),
                ApiEvaluationSortBy.NAME,
                {"name": "quality", "target_kind": ApiTargetKind.AILLM_RUNTIME},
                ListEvaluationsQuery(
                    4, 5, EvaluationSortBy.NAME, SortOrder.ASC, "quality", TargetKind.AILLM_RUNTIME
                ),
                id="evaluations",
            ),
            pytest.param(
                EvaluationRestMapper.to_list_evaluation_cases_query,
                (EVALUATION_ID,),
                ApiEvaluationCaseSortBy.UPDATED_AT,
                {"kind": ApiEvaluationCaseKind.TRAJECTORY},
                ListEvaluationCasesQuery(
                    EVALUATION_ID,
                    4,
                    5,
                    EvaluationCaseSortBy.UPDATED_AT,
                    SortOrder.ASC,
                    EvaluationCaseKind.TRAJECTORY,
                ),
                id="evaluation-cases",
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

    @pytest.mark.parametrize("field", ["name", "target", "evaluator", "repetitions", "concurrency"])
    def test_when_patch_explicitly_nulls_required_field_expect_validation_error(
        self, field: str
    ) -> None:
        request = UpdateEvaluationRequest(**{field: None})
        with pytest.raises(ValidationError, match=f"{field} cannot be null"):
            EvaluationRestMapper.to_update_evaluation_command(an_evaluation(), request)

    @pytest.mark.parametrize(
        "kind", [TargetKind.LITELLM, TargetKind.AILLM_RUNTIME], ids=["litellm", "aillm-runtime"]
    )
    @pytest.mark.parametrize(
        "metric",
        [
            DeepEvalMetricKind.G_EVAL,
            DeepEvalMetricKind.ANSWER_RELEVANCY,
            DeepEvalMetricKind.TOXICITY,
        ],
        ids=["g-eval", "answer-relevancy", "toxicity"],
    )
    def test_when_model_target_is_mapped_expect_contract_round_trip(
        self, kind: TargetKind, metric: DeepEvalMetricKind
    ) -> None:
        original = replace(an_evaluation(), description="Customer order response quality")
        evaluation = replace(
            original,
            target=TargetConfiguration(kind=kind, profile="runtime", model="openai/gpt-4.1-mini"),
            evaluator=replace(
                original.evaluator,
                metric=metric,
                criteria="The answer must be accurate."
                if metric is DeepEvalMetricKind.G_EVAL
                else None,
            ),
        )
        payload = EvaluationRestMapper.to_evaluation(evaluation).to_dict()
        command = EvaluationRestMapper.to_create_evaluation_command(
            CreateEvaluationRequest.from_dict(payload)
        )
        assert payload["target"]["model"] == evaluation.target.model
        assert command == CreateEvaluationCommand(
            name=evaluation.name,
            description=evaluation.description,
            target=evaluation.target,
            evaluator=evaluation.evaluator,
            repetitions=evaluation.repetitions,
            concurrency=evaluation.concurrency,
        )
        assert payload == {
            "id": evaluation.identifier,
            "name": evaluation.name,
            "description": evaluation.description,
            "target": {
                "kind": kind.value,
                "profile": evaluation.target.profile,
                "model": evaluation.target.model,
            },
            "evaluator": {
                "profile": evaluation.evaluator.profile,
                "model": evaluation.evaluator.model,
                "metric": metric.value,
                "criteria": evaluation.evaluator.criteria,
                "threshold": evaluation.evaluator.threshold,
            },
            "repetitions": evaluation.repetitions,
            "concurrency": evaluation.concurrency,
            "createdAt": evaluation.created_at,
            "updatedAt": evaluation.updated_at,
        }

    def test_when_trajectory_is_direct_object_expect_create_and_read_round_trip(self) -> None:
        request = CreateEvaluationCaseRequest.from_dict(
            {
                "kind": "TRAJECTORY",
                "input": "Find the customer order.",
                "expectedOutput": "The order status.",
                "trajectory": {
                    "expectedSteps": [{"kind": "TOOL", "name": "get_order"}],
                    "forbiddenSteps": [{"kind": "AGENT", "name": "billing"}],
                    "strictOrder": False,
                },
            }
        )
        command = EvaluationRestMapper.to_create_case_command(EVALUATION_ID, request)
        evaluation_case = EvaluationCase(
            identifier=CASE_ID,
            evaluation_id=EVALUATION_ID,
            kind=command.kind,
            input=command.input,
            messages=command.messages,
            expected_output=command.expected_output,
            expected_steps=command.expected_steps,
            forbidden_steps=command.forbidden_steps,
            strict_order=command.strict_order,
            created_at=NOW,
            updated_at=NOW,
        )
        response = EvaluationRestMapper.to_evaluation_case(evaluation_case).to_dict()
        assert command.kind is EvaluationCaseKind.TRAJECTORY
        assert command.expected_steps[0].kind is TraceStepKind.TOOL
        assert command.forbidden_steps[0].kind is TraceStepKind.AGENT
        assert command.strict_order is False
        assert response["trajectory"] == {
            "expectedSteps": [{"kind": "TOOL", "name": "get_order"}],
            "forbiddenSteps": [{"kind": "AGENT", "name": "billing"}],
            "strictOrder": False,
        }
