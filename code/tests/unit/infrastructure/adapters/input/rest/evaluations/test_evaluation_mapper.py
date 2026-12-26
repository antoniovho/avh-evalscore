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
from avh_evalscore_server.models.scorecard import Scorecard as ApiScorecard
from avh_evalscore_server.models.sort_order import SortOrder as ApiSortOrder
from avh_evalscore_server.models.target_kind import TargetKind as ApiTargetKind
from avh_evalscore_server.models.update_evaluation_request import UpdateEvaluationRequest
from fastapi.exceptions import RequestValidationError

from evalscore.application.commands.evaluations import CreateEvaluationCommand
from evalscore.application.queries.evaluations import (
    EvaluationCaseSortBy,
    EvaluationSortBy,
    ListEvaluationCasesQuery,
    ListEvaluationsQuery,
)
from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.evaluations.evaluation import (
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase, EvaluationCaseKind
from evalscore.domain.model.evaluations.metric_catalog import MetricKind
from evalscore.domain.model.evaluations.scorecard import MetricSpec, Scorecard
from evalscore.domain.model.exceptions.judge_required_error import JudgeRequiredError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_reference import PromptRef, PromptSource
from evalscore.domain.model.traces.evaluation_trace import TraceStepKind
from evalscore.infrastructure.adapters.input.rest.evaluations.evaluation_mapper import (
    EvaluationRestMapper,
)
from tests.mothers.evaluations import (
    a_case_details,
    a_deterministic_metric,
    a_judged_metric,
    a_scorecard,
    a_trajectory_case,
    an_agent_target,
    an_evaluation,
)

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

    @pytest.mark.parametrize("field", ["name", "target", "scorecard", "repetitions", "concurrency"])
    def test_when_patch_explicitly_nulls_required_field_expect_request_validation_error(
        self, field: str
    ) -> None:
        request = UpdateEvaluationRequest(**{field: None})

        with pytest.raises(RequestValidationError) as raised:
            EvaluationRestMapper.to_update_evaluation_command(an_evaluation(), request)

        assert raised.value.errors() == [
            {
                "type": "value_error",
                "loc": ("body", field),
                "msg": f"{field} cannot be null",
                "input": None,
            }
        ]

    @pytest.mark.parametrize(
        "kind", [TargetKind.LITELLM, TargetKind.AILLM_RUNTIME], ids=["litellm", "aillm-runtime"]
    )
    @pytest.mark.parametrize(
        "scorecard",
        [
            a_scorecard(),
            a_scorecard(a_judged_metric(), replace(a_deterministic_metric(), weight=2.5)),
            a_scorecard(
                MetricSpec(
                    identifier="order-id",
                    kind=MetricKind.PATTERN_MATCH,
                    threshold=1.0,
                    weight=1.0,
                    params={"pattern": "ORD-\\d+", "ignoreCase": True},
                )
            ),
        ],
        ids=["judged", "mixed", "without-judge"],
    )
    def test_when_model_target_is_mapped_expect_contract_round_trip(
        self, kind: TargetKind, scorecard: Scorecard
    ) -> None:
        evaluation = replace(
            an_evaluation(),
            description="Customer order response quality",
            target=TargetConfiguration(kind=kind, profile="runtime", model="openai/gpt-4.1-mini"),
            scorecard=scorecard,
        )

        payload = EvaluationRestMapper.to_evaluation(evaluation).to_dict()
        command = EvaluationRestMapper.to_create_evaluation_command(
            CreateEvaluationRequest.from_dict(payload)
        )

        assert command == CreateEvaluationCommand(
            name=evaluation.name,
            description=evaluation.description,
            target=evaluation.target,
            scorecard=scorecard,
            repetitions=evaluation.repetitions,
            concurrency=evaluation.concurrency,
        )
        assert payload["target"] == {
            "kind": kind.value,
            "profile": evaluation.target.profile,
            "model": evaluation.target.model,
        } | ({"maxAgentTurns": 5} if kind is TargetKind.LITELLM else {})
        assert payload["scorecard"]["metrics"] == [
            {
                "id": metric.identifier,
                "kind": metric.kind.value,
                "threshold": metric.threshold,
                "weight": metric.weight,
                "params": dict(metric.params),
            }
            for metric in scorecard.metrics
        ]
        assert ("judge" in payload["scorecard"]) is (scorecard.judge is not None)

    def test_when_agent_target_is_mapped_expect_contract_round_trip(self) -> None:
        evaluation = replace(an_evaluation(), target=an_agent_target())

        payload = EvaluationRestMapper.to_evaluation(evaluation).to_dict()
        command = EvaluationRestMapper.to_create_evaluation_command(
            CreateEvaluationRequest.from_dict(payload)
        )

        assert command.target == evaluation.target
        assert payload["target"] == {
            "kind": "LITELLM",
            "profile": "gw",
            "model": "openai/gpt-4.1-mini",
            "parameters": {"temperature": 0, "maxTokens": 256, "topP": 1, "seed": 42},
            "toolset": [
                {
                    "name": "get_order",
                    "description": "Returns the status of an order.",
                    "parameters": {
                        "type": "object",
                        "properties": {"orderId": {"type": "string"}},
                        "required": ["orderId"],
                    },
                    "responses": [
                        {"arguments": {"orderId": "A-1"}, "output": '{"status":"SHIPPED"}'}
                    ],
                    "defaultOutput": '{"error":"order not found"}',
                }
            ],
            "maxAgentTurns": 3,
        }

    @pytest.mark.parametrize(
        ("reference", "expected"),
        [
            (
                PromptRef(PromptSource.LITELLM, "support-agent", 2),
                {"source": "LITELLM", "promptId": "support-agent", "version": 2},
            ),
            (
                PromptRef(PromptSource.LOCAL, "3fa85f64-5717-4562-b3fc-2c963f66afa6"),
                {"source": "LOCAL", "promptId": "3fa85f64-5717-4562-b3fc-2c963f66afa6"},
            ),
        ],
        ids=["litellm-pinned", "local-latest"],
    )
    def test_when_target_has_prompt_expect_contract_round_trip(self, reference, expected) -> None:
        target = TargetConfiguration(
            kind=TargetKind.LITELLM, profile="gw", model="openai/gpt-4.1-mini", prompt=reference
        )
        evaluation = replace(an_evaluation(), target=target)

        payload = EvaluationRestMapper.to_evaluation(evaluation).to_dict()
        command = EvaluationRestMapper.to_create_evaluation_command(
            CreateEvaluationRequest.from_dict(payload)
        )

        assert payload["target"]["prompt"] == expected
        assert command.target == target

    def test_when_agent_toolset_repeats_names_expect_validation_error(self) -> None:
        payload = EvaluationRestMapper.to_evaluation(
            replace(an_evaluation(), target=an_agent_target())
        ).to_dict()
        payload["target"]["toolset"] *= 2

        with pytest.raises(ValidationError, match="names must be unique"):
            EvaluationRestMapper.to_create_evaluation_command(
                CreateEvaluationRequest.from_dict(payload)
            )

    def test_when_scorecard_needs_missing_judge_expect_validation_error(self) -> None:
        request = UpdateEvaluationRequest(
            scorecard=ApiScorecard.from_dict(
                {
                    "metrics": [
                        {
                            "id": "accuracy",
                            "kind": "G_EVAL",
                            "threshold": 0.8,
                            "weight": 1,
                            "params": {"criteria": "Be accurate."},
                        }
                    ]
                }
            )
        )

        with pytest.raises(JudgeRequiredError) as raised:
            EvaluationRestMapper.to_update_evaluation_command(an_evaluation(), request)

        assert raised.value.metric_ids == ("accuracy",)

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

    def test_when_case_has_details_expect_create_and_read_round_trip(self) -> None:
        details = {
            "variables": {"customerName": "Ada", "limits": {"items": 3}},
            "context": ["Orders ship within 24 hours."],
            "retrievalContext": ["ORD-123 left the warehouse on Monday."],
            "expectedTools": [
                {"name": "get_order", "arguments": {"orderId": "ORD-123"}},
                {"name": "notify_customer"},
            ],
            "tags": ["orders", "regression"],
        }
        request = CreateEvaluationCaseRequest.from_dict(
            {"kind": "SINGLE_TURN", "input": "Where is my order?", **details}
        )

        command = EvaluationRestMapper.to_create_case_command(EVALUATION_ID, request)
        evaluation_case = replace(a_trajectory_case(), details=command.details)
        response = EvaluationRestMapper.to_evaluation_case(evaluation_case).to_dict()

        assert command.details == a_case_details()
        assert {key: response[key] for key in details} == details

    def test_when_case_has_no_details_expect_detail_fields_omitted(self) -> None:
        response = EvaluationRestMapper.to_evaluation_case(a_trajectory_case()).to_dict()

        assert not {"variables", "context", "retrievalContext", "expectedTools", "tags"} & set(
            response
        )
