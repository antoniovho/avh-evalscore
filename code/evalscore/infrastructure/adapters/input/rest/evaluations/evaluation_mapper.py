from enum import Enum
from typing import Any
from uuid import UUID

from avh_evalscore_server.models.create_evaluation_case_request import CreateEvaluationCaseRequest
from avh_evalscore_server.models.create_evaluation_request import CreateEvaluationRequest
from avh_evalscore_server.models.create_multi_turn_evaluation_case_request import (
    CreateMultiTurnEvaluationCaseRequest,
)
from avh_evalscore_server.models.create_single_turn_evaluation_case_request import (
    CreateSingleTurnEvaluationCaseRequest,
)
from avh_evalscore_server.models.create_trajectory_evaluation_case_request import (
    CreateTrajectoryEvaluationCaseRequest,
)
from avh_evalscore_server.models.evaluation import Evaluation as ApiEvaluation
from avh_evalscore_server.models.evaluation_case import EvaluationCase as ApiEvaluationCase
from avh_evalscore_server.models.evaluation_case_list_response import EvaluationCaseListResponse
from avh_evalscore_server.models.evaluation_list_response import EvaluationListResponse
from avh_evalscore_server.models.lite_llm_target import LiteLLMTarget
from avh_evalscore_server.models.pagination import Pagination
from avh_evalscore_server.models.scorecard import Scorecard as ApiScorecard
from avh_evalscore_server.models.simulated_tool import SimulatedTool as ApiSimulatedTool
from avh_evalscore_server.models.target_configuration import (
    TargetConfiguration as ApiTargetConfiguration,
)
from avh_evalscore_server.models.update_evaluation_request import UpdateEvaluationRequest

from evalscore.application.commands.evaluations import (
    CreateEvaluationCaseCommand,
    CreateEvaluationCommand,
    UpdateEvaluationCaseCommand,
    UpdateEvaluationCommand,
)
from evalscore.application.queries.evaluations import (
    EvaluationCasePage,
    EvaluationCaseSortBy,
    EvaluationPage,
    EvaluationSortBy,
    ListEvaluationCasesQuery,
    ListEvaluationsQuery,
)
from evalscore.domain.model.evaluations.agent_toolset import (
    DEFAULT_MAX_AGENT_TURNS,
    AgentToolset,
    ModelParameters,
    SimulatedTool,
    SimulatedToolResponse,
)
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    ConversationMessage,
    EvaluationCase,
    EvaluationCaseDetails,
    EvaluationCaseKind,
    ExpectedTool,
    TrajectoryStepExpectation,
)
from evalscore.domain.model.evaluations.metric_catalog import MetricKind
from evalscore.domain.model.evaluations.scorecard import (
    JudgeConfiguration,
    MetricSpec,
    Scorecard,
)
from evalscore.domain.model.traces.evaluation_trace import TraceStepKind
from evalscore.infrastructure.adapters.input.rest.common.api_value import enum_value, sort_order
from evalscore.infrastructure.adapters.input.rest.common.request_validation import invalid_request
from evalscore.infrastructure.adapters.input.rest.prompts.prompt_mapper import PromptRestMapper
from evalscore.infrastructure.adapters.input.rest.traces.trace_mapper import TraceRestMapper

ApiCreateCase = (
    CreateSingleTurnEvaluationCaseRequest
    | CreateMultiTurnEvaluationCaseRequest
    | CreateTrajectoryEvaluationCaseRequest
)


class EvaluationRestMapper:
    """Map REST values for evaluation."""

    @staticmethod
    def to_create_evaluation_command(request: CreateEvaluationRequest) -> CreateEvaluationCommand:
        return CreateEvaluationCommand(
            name=request.name,
            description=request.description,
            target=EvaluationRestMapper._target_from_api(request.target),
            scorecard=EvaluationRestMapper._scorecard_from_api(request.scorecard),
            repetitions=_required(request.repetitions, "repetitions"),
            concurrency=_required(request.concurrency, "concurrency"),
        )

    @staticmethod
    def to_update_evaluation_command(
        current: Evaluation, request: UpdateEvaluationRequest
    ) -> UpdateEvaluationCommand:
        fields = request.model_fields_set
        return UpdateEvaluationCommand(
            name=_required(request.name, "name") if "name" in fields else current.name,
            description=request.description if "description" in fields else current.description,
            target=(
                EvaluationRestMapper._target_from_api(_required(request.target, "target"))
                if "target" in fields
                else current.target
            ),
            scorecard=(
                EvaluationRestMapper._scorecard_from_api(_required(request.scorecard, "scorecard"))
                if "scorecard" in fields
                else current.scorecard
            ),
            repetitions=(
                _required(request.repetitions, "repetitions")
                if "repetitions" in fields
                else current.repetitions
            ),
            concurrency=(
                _required(request.concurrency, "concurrency")
                if "concurrency" in fields
                else current.concurrency
            ),
        )

    @staticmethod
    def to_create_case_command(
        evaluation_id: UUID, request: CreateEvaluationCaseRequest
    ) -> CreateEvaluationCaseCommand:
        return CreateEvaluationCaseCommand(
            evaluation_id=evaluation_id,
            **EvaluationRestMapper._case_fields(_required(request.actual_instance, "case")),
        )

    @staticmethod
    def to_update_case_command(request: CreateEvaluationCaseRequest) -> UpdateEvaluationCaseCommand:
        return EvaluationRestMapper.to_case_content(_required(request.actual_instance, "case"))

    @staticmethod
    def to_case_content(case: ApiCreateCase) -> UpdateEvaluationCaseCommand:
        """Map one concrete create-case request variant to fully resolved case content."""
        return UpdateEvaluationCaseCommand(**EvaluationRestMapper._case_fields(case))

    @staticmethod
    def to_list_evaluations_query(
        offset: int | None,
        limit: int | None,
        order: str | Enum | None,
        sort_by: str | Enum | None,
        name: str | None,
        target_kind: str | Enum | None,
    ) -> ListEvaluationsQuery:
        return ListEvaluationsQuery(
            offset=0 if offset is None else offset,
            limit=20 if limit is None else limit,
            sort_by=EvaluationSortBy(enum_value(sort_by or EvaluationSortBy.CREATED_AT)),
            order=sort_order(order),
            name=name,
            target_kind=TargetKind(enum_value(target_kind)) if target_kind else None,
        )

    @staticmethod
    def to_list_evaluation_cases_query(
        evaluation_id: UUID,
        offset: int | None,
        limit: int | None,
        order: str | Enum | None,
        sort_by: str | Enum | None,
        kind: str | Enum | None,
    ) -> ListEvaluationCasesQuery:
        return ListEvaluationCasesQuery(
            evaluation_id=evaluation_id,
            offset=0 if offset is None else offset,
            limit=20 if limit is None else limit,
            sort_by=EvaluationCaseSortBy(enum_value(sort_by or EvaluationCaseSortBy.CREATED_AT)),
            order=sort_order(order),
            kind=EvaluationCaseKind(enum_value(kind)) if kind else None,
        )

    @staticmethod
    def to_evaluation(evaluation: Evaluation) -> ApiEvaluation:
        return ApiEvaluation.from_dict(
            {
                "id": str(evaluation.identifier),
                "name": evaluation.name,
                "description": evaluation.description,
                "target": EvaluationRestMapper._target_to_api(evaluation.target),
                "scorecard": EvaluationRestMapper._scorecard_to_api(evaluation.scorecard),
                "repetitions": evaluation.repetitions,
                "concurrency": evaluation.concurrency,
                "createdAt": evaluation.created_at.isoformat(),
                "updatedAt": evaluation.updated_at.isoformat(),
            }
        )

    @staticmethod
    def to_evaluation_case(evaluation_case: EvaluationCase) -> ApiEvaluationCase:
        payload: dict[str, Any] = {
            "id": str(evaluation_case.identifier),
            "kind": evaluation_case.kind.value,
            "expectedOutput": evaluation_case.expected_output,
            "createdAt": evaluation_case.created_at.isoformat(),
            "updatedAt": evaluation_case.updated_at.isoformat(),
        }
        if evaluation_case.kind is EvaluationCaseKind.MULTI_TURN:
            payload["messages"] = [
                {"role": message.role, "content": message.content}
                for message in evaluation_case.messages
            ]
        else:
            payload["input"] = evaluation_case.input
        if evaluation_case.kind is EvaluationCaseKind.TRAJECTORY:
            trajectory: dict[str, Any] = {"strictOrder": evaluation_case.strict_order}
            if evaluation_case.expected_steps:
                trajectory["expectedSteps"] = [
                    TraceRestMapper.to_step_expectation(step)
                    for step in evaluation_case.expected_steps
                ]
            if evaluation_case.forbidden_steps:
                trajectory["forbiddenSteps"] = [
                    TraceRestMapper.to_step_expectation(step)
                    for step in evaluation_case.forbidden_steps
                ]
            payload["trajectory"] = trajectory
        payload.update(EvaluationRestMapper._details_to_api(evaluation_case.details))
        return ApiEvaluationCase.from_dict(payload)

    @staticmethod
    def to_case_export_record(evaluation_case: EvaluationCase) -> dict[str, Any]:
        """Return the create-request shape of a case, without server-generated fields."""
        record = EvaluationRestMapper.to_evaluation_case(evaluation_case).to_dict()
        for server_field in ("id", "createdAt", "updatedAt"):
            record.pop(server_field, None)
        return record

    @staticmethod
    def to_evaluation_page(page: EvaluationPage) -> EvaluationListResponse:
        return EvaluationListResponse(
            data=[EvaluationRestMapper.to_evaluation(item) for item in page.data],
            pagination=Pagination(offset=page.offset, limit=page.limit, total=page.total),
        )

    @staticmethod
    def to_evaluation_case_page(page: EvaluationCasePage) -> EvaluationCaseListResponse:
        return EvaluationCaseListResponse(
            data=[EvaluationRestMapper.to_evaluation_case(item) for item in page.data],
            pagination=Pagination(offset=page.offset, limit=page.limit, total=page.total),
        )

    @staticmethod
    def _target_from_api(target: ApiTargetConfiguration) -> TargetConfiguration:
        value = _required(target.actual_instance, "target")
        if not isinstance(value, LiteLLMTarget):
            return TargetConfiguration(
                kind=TargetKind(value.kind),
                profile=value.profile,
                model=getattr(value, "model", None),
            )
        parameters = value.parameters
        return TargetConfiguration(
            kind=TargetKind.LITELLM,
            profile=value.profile,
            model=value.model,
            parameters=(
                ModelParameters(
                    temperature=parameters.temperature,
                    max_tokens=parameters.max_tokens,
                    top_p=parameters.top_p,
                    seed=parameters.seed,
                )
                if parameters is not None
                else None
            ),
            toolset=(
                AgentToolset(tools=tuple(_simulated_tool_from_api(tool) for tool in value.toolset))
                if value.toolset is not None
                else None
            ),
            max_agent_turns=(
                value.max_agent_turns
                if value.max_agent_turns is not None
                else DEFAULT_MAX_AGENT_TURNS
            ),
            prompt=(
                PromptRestMapper.to_prompt_ref(value.prompt) if value.prompt is not None else None
            ),
        )

    @staticmethod
    def _target_to_api(target: TargetConfiguration) -> dict[str, Any]:
        payload: dict[str, Any] = {"kind": target.kind.value, "profile": target.profile}
        if target.kind in {TargetKind.LITELLM, TargetKind.AILLM_RUNTIME}:
            payload["model"] = target.model
        if target.kind is not TargetKind.LITELLM:
            return payload
        if target.parameters is not None:
            payload["parameters"] = {
                key: value
                for key, value in (
                    ("temperature", target.parameters.temperature),
                    ("maxTokens", target.parameters.max_tokens),
                    ("topP", target.parameters.top_p),
                    ("seed", target.parameters.seed),
                )
                if value is not None
            }
        if target.toolset is not None:
            payload["toolset"] = [_simulated_tool_to_api(tool) for tool in target.toolset.tools]
        payload["maxAgentTurns"] = target.max_agent_turns
        if target.prompt is not None:
            payload["prompt"] = PromptRestMapper.prompt_ref_to_api(target.prompt)
        return payload

    @staticmethod
    def _scorecard_from_api(scorecard: ApiScorecard) -> Scorecard:
        judge = scorecard.judge
        return Scorecard(
            judge=(
                JudgeConfiguration(profile=judge.profile, model=judge.model)
                if judge is not None
                else None
            ),
            metrics=tuple(
                MetricSpec(
                    identifier=metric.id,
                    kind=MetricKind(enum_value(metric.kind)),
                    threshold=float(metric.threshold),
                    weight=float(metric.weight),
                    params=dict(metric.params),
                )
                for metric in scorecard.metrics
            ),
        )

    @staticmethod
    def _scorecard_to_api(scorecard: Scorecard) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "metrics": [
                {
                    "id": metric.identifier,
                    "kind": metric.kind.value,
                    "threshold": metric.threshold,
                    "weight": metric.weight,
                    "params": dict(metric.params),
                }
                for metric in scorecard.metrics
            ]
        }
        if scorecard.judge is not None:
            payload["judge"] = {"profile": scorecard.judge.profile, "model": scorecard.judge.model}
        return payload

    @staticmethod
    def _case_fields(case: ApiCreateCase) -> dict[str, Any]:
        kind = EvaluationCaseKind(case.kind)
        messages = tuple(
            ConversationMessage(role=message.role, content=message.content)
            for message in getattr(case, "messages", [])
        )
        expected_steps: tuple[TrajectoryStepExpectation, ...] = ()
        forbidden_steps: tuple[TrajectoryStepExpectation, ...] = ()
        strict_order = True
        if isinstance(case, CreateTrajectoryEvaluationCaseRequest):
            trajectory = case.trajectory
            expected_steps = tuple(
                EvaluationRestMapper._trajectory_step_from_api(step)
                for step in (getattr(trajectory, "expected_steps", None) or [])
            )
            forbidden_steps = tuple(
                EvaluationRestMapper._trajectory_step_from_api(step)
                for step in (getattr(trajectory, "forbidden_steps", None) or [])
            )
            strict_order = getattr(trajectory, "strict_order", True)
        return {
            "kind": kind,
            "input": getattr(case, "input", None),
            "messages": messages,
            "expected_output": getattr(case, "expected_output", None),
            "expected_steps": expected_steps,
            "forbidden_steps": forbidden_steps,
            "strict_order": strict_order,
            "details": EvaluationCaseDetails(
                variables=dict(case.variables or {}),
                context=tuple(case.context or ()),
                retrieval_context=tuple(case.retrieval_context or ()),
                expected_tools=tuple(
                    ExpectedTool(
                        name=tool.name,
                        arguments=dict(tool.arguments) if tool.arguments is not None else None,
                    )
                    for tool in (case.expected_tools or ())
                ),
                tags=tuple(case.tags or ()),
            ),
        }

    @staticmethod
    def _details_to_api(details: EvaluationCaseDetails) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        if details.variables:
            payload["variables"] = dict(details.variables)
        if details.context:
            payload["context"] = list(details.context)
        if details.retrieval_context:
            payload["retrievalContext"] = list(details.retrieval_context)
        if details.expected_tools:
            payload["expectedTools"] = [
                {"name": tool.name, "arguments": dict(tool.arguments)}
                if tool.arguments is not None
                else {"name": tool.name}
                for tool in details.expected_tools
            ]
        if details.tags:
            payload["tags"] = list(details.tags)
        return payload

    @staticmethod
    def _trajectory_step_from_api(step: Any) -> TrajectoryStepExpectation:
        return TrajectoryStepExpectation(kind=TraceStepKind(enum_value(step.kind)), name=step.name)


def _simulated_tool_from_api(tool: ApiSimulatedTool) -> SimulatedTool:
    return SimulatedTool(
        name=tool.name,
        description=tool.description,
        parameters=tool.parameters,
        responses=tuple(
            SimulatedToolResponse(arguments=response.arguments, output=response.output)
            for response in tool.responses or ()
        ),
        default_output=tool.default_output,
    )


def _simulated_tool_to_api(tool: SimulatedTool) -> dict[str, Any]:
    payload: dict[str, Any] = {"name": tool.name}
    if tool.description is not None:
        payload["description"] = tool.description
    if tool.parameters is not None:
        payload["parameters"] = dict(tool.parameters)
    if tool.responses:
        payload["responses"] = [
            {"arguments": dict(response.arguments), "output": response.output}
            for response in tool.responses
        ]
    if tool.default_output is not None:
        payload["defaultOutput"] = tool.default_output
    return payload


def _required[T](value: T | None, field: str) -> T:
    if value is None:
        raise invalid_request(("body", field), f"{field} cannot be null")
    return value
