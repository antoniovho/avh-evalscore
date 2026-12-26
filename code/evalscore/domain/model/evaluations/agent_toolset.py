"""Sampling parameters and simulated tools that let a model target run as an agent."""

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from evalscore.domain.model.exceptions.validation_error import ValidationError

MAX_TOOLSET_SIZE = 50
MAX_TOOL_RESPONSES = 50
MAX_TOOL_DESCRIPTION_LENGTH = 1024
MAX_TOOL_OUTPUT_LENGTH = 100_000
MIN_AGENT_TURNS = 1
MAX_AGENT_TURNS = 20
DEFAULT_MAX_AGENT_TURNS = 5
_TOOL_NAME_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")


@dataclass(frozen=True)
class ModelParameters:
    """Sampling parameters sent with every target model call; ``None`` keeps the default."""

    temperature: float | None = None
    max_tokens: int | None = None
    top_p: float | None = None
    seed: int | None = None

    def __post_init__(self) -> None:
        if self.temperature is not None and not _in_range(self.temperature, 0, 2):
            raise ValidationError("target temperature must be between 0 and 2")
        if self.top_p is not None and not _in_range(self.top_p, 0, 1):
            raise ValidationError("target topP must be between 0 and 1")
        if self.max_tokens is not None and not 1 <= self.max_tokens <= 1_000_000:
            raise ValidationError("target maxTokens must be between 1 and 1000000")


@dataclass(frozen=True)
class SimulatedToolResponse:
    """Fixed output returned when every configured argument equals the call argument."""

    arguments: Mapping[str, object]
    output: str

    def __post_init__(self) -> None:
        _validate_output(self.output, "response output")

    def matches(self, arguments: Mapping[str, object]) -> bool:
        """Return whether the call sends every configured argument with the same value."""
        return all(
            key in arguments and arguments[key] == value for key, value in self.arguments.items()
        )


@dataclass(frozen=True)
class SimulatedTool:
    """Simulated function tool: answered by the first matching response or the default."""

    name: str
    description: str | None = None
    parameters: Mapping[str, object] | None = None
    responses: tuple[SimulatedToolResponse, ...] = ()
    default_output: str | None = None

    def __post_init__(self) -> None:
        if not _TOOL_NAME_PATTERN.fullmatch(self.name):
            raise ValidationError(
                f"tool name '{self.name}' must have 1 to 64 letters, digits, '_' or '-'"
            )
        if self.description is not None and not (
            0 < len(self.description) <= MAX_TOOL_DESCRIPTION_LENGTH
        ):
            raise ValidationError(
                f"tool '{self.name}' description must have between 1 and "
                f"{MAX_TOOL_DESCRIPTION_LENGTH} characters"
            )
        if len(self.responses) > MAX_TOOL_RESPONSES:
            raise ValidationError(
                f"tool '{self.name}' cannot define more than {MAX_TOOL_RESPONSES} responses"
            )
        if self.default_output is not None:
            _validate_output(self.default_output, f"tool '{self.name}' defaultOutput")
        if self.parameters is not None:
            try:
                Draft202012Validator.check_schema(self.parameters)
            except SchemaError as error:
                raise ValidationError(
                    f"tool '{self.name}' parameters is not a valid JSON Schema: {error.message}"
                ) from error

    def respond(self, arguments: Mapping[str, object]) -> str | None:
        """Return the simulated output for a call, or ``None`` when nothing matches."""
        for response in self.responses:
            if response.matches(arguments):
                return response.output
        return self.default_output


@dataclass(frozen=True)
class AgentToolset:
    """Simulated tools offered to a model target, with unique names."""

    tools: tuple[SimulatedTool, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not 1 <= len(self.tools) <= MAX_TOOLSET_SIZE:
            raise ValidationError(f"a toolset requires between 1 and {MAX_TOOLSET_SIZE} tools")
        names = [tool.name for tool in self.tools]
        if len(set(names)) != len(names):
            raise ValidationError("toolset tool names must be unique")

    def tool(self, name: str) -> SimulatedTool | None:
        """Return the tool with this name, if offered."""
        return next((tool for tool in self.tools if tool.name == name), None)

    @property
    def names(self) -> tuple[str, ...]:
        """Return the names of the offered tools, in configuration order."""
        return tuple(tool.name for tool in self.tools)


def _in_range(value: float, lower: float, upper: float) -> bool:
    return math.isfinite(value) and lower <= value <= upper


def _validate_output(output: str, label: str) -> None:
    if len(output) > MAX_TOOL_OUTPUT_LENGTH:
        raise ValidationError(f"{label} cannot exceed {MAX_TOOL_OUTPUT_LENGTH} characters")
