from collections.abc import Mapping

from evalscore.domain.model.evaluations.agent_toolset import (
    DEFAULT_MAX_AGENT_TURNS,
    AgentToolset,
    ModelParameters,
    SimulatedTool,
    SimulatedToolResponse,
)
from evalscore.domain.model.evaluations.evaluation import TargetConfiguration, TargetKind
from evalscore.infrastructure.adapters.output.commons.persistence.values import (
    _as_list,
    _as_mapping,
    _as_mapping_value,
    _as_optional_mapping,
    _as_optional_string,
    _as_string,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.mappers.prompt_reference_mapper import (  # noqa: E501
    prompt_ref_from_payload,
    prompt_ref_to_payload,
)


def target_to_payload(target: TargetConfiguration) -> dict[str, object]:
    """Serialize target configuration without introducing secrets."""
    payload: dict[str, object] = {
        "kind": target.kind.value,
        "profile": target.profile,
        "model": target.model,
    }
    if target.kind is not TargetKind.LITELLM:
        return payload
    parameters = target.parameters
    payload["parameters"] = (
        {
            "temperature": parameters.temperature,
            "max_tokens": parameters.max_tokens,
            "top_p": parameters.top_p,
            "seed": parameters.seed,
        }
        if parameters is not None
        else None
    )
    payload["toolset"] = (
        [_tool_to_payload(tool) for tool in target.toolset.tools]
        if target.toolset is not None
        else None
    )
    payload["max_agent_turns"] = target.max_agent_turns
    payload["prompt"] = prompt_ref_to_payload(target.prompt) if target.prompt is not None else None
    return payload


def target_from_payload(payload: Mapping[str, object]) -> TargetConfiguration:
    """Deserialize target configuration, treating keys absent from older rows as unset."""
    parameters = _as_optional_mapping(payload, "parameters")
    prompt = _as_optional_mapping(payload, "prompt")
    toolset = payload.get("toolset")
    max_agent_turns = payload.get("max_agent_turns", DEFAULT_MAX_AGENT_TURNS)
    if isinstance(max_agent_turns, bool) or not isinstance(max_agent_turns, int):
        raise ValueError("max_agent_turns must be an integer")
    return TargetConfiguration(
        kind=TargetKind(_as_string(payload, "kind")),
        profile=_as_string(payload, "profile"),
        model=_as_optional_string(payload, "model"),
        parameters=_parameters_from_payload(parameters) if parameters is not None else None,
        toolset=(
            AgentToolset(
                tools=tuple(
                    _tool_from_payload(_as_mapping_value(tool, "tool"))
                    for tool in _as_list(payload, "toolset")
                )
            )
            if toolset is not None
            else None
        ),
        max_agent_turns=max_agent_turns,
        prompt=prompt_ref_from_payload(prompt) if prompt is not None else None,
    )


def _tool_to_payload(tool: SimulatedTool) -> dict[str, object]:
    return {
        "name": tool.name,
        "description": tool.description,
        "parameters": dict(tool.parameters) if tool.parameters is not None else None,
        "responses": [
            {"arguments": dict(response.arguments), "output": response.output}
            for response in tool.responses
        ],
        "default_output": tool.default_output,
    }


def _tool_from_payload(payload: Mapping[str, object]) -> SimulatedTool:
    parameters = _as_optional_mapping(payload, "parameters")
    return SimulatedTool(
        name=_as_string(payload, "name"),
        description=_as_optional_string(payload, "description"),
        parameters=dict(parameters) if parameters is not None else None,
        responses=tuple(
            SimulatedToolResponse(
                arguments=dict(_as_mapping(response, "arguments")),
                output=_as_string(response, "output"),
            )
            for response in (
                _as_mapping_value(item, "response") for item in _as_list(payload, "responses")
            )
        ),
        default_output=_as_optional_string(payload, "default_output"),
    )


def _parameters_from_payload(payload: Mapping[str, object]) -> ModelParameters:
    return ModelParameters(
        temperature=_optional_number(payload, "temperature"),
        max_tokens=_optional_integer(payload, "max_tokens"),
        top_p=_optional_number(payload, "top_p"),
        seed=_optional_integer(payload, "seed"),
    )


def _optional_number(payload: Mapping[str, object], key: str) -> float | None:
    value = payload.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be numeric when present")
    return value


def _optional_integer(payload: Mapping[str, object], key: str) -> int | None:
    value = payload.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{key} must be an integer when present")
    return value
