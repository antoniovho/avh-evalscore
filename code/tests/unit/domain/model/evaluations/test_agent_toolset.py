import pytest

from evalscore.domain.model.evaluations.agent_toolset import (
    AgentToolset,
    ModelParameters,
    SimulatedTool,
    SimulatedToolResponse,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError


class TestModelParameters:
    @pytest.mark.parametrize(
        ("parameters", "message"),
        [
            ({"temperature": 2.1}, "temperature must be between 0 and 2"),
            ({"temperature": float("nan")}, "temperature must be between 0 and 2"),
            ({"top_p": -0.1}, "topP must be between 0 and 1"),
            ({"max_tokens": 0}, "maxTokens must be between 1 and 1000000"),
        ],
    )
    def test_when_parameter_is_out_of_range_expect_validation_error(
        self, parameters: dict[str, float], message: str
    ) -> None:
        with pytest.raises(ValidationError, match=message):
            ModelParameters(**parameters)

    def test_when_parameters_are_at_their_bounds_expect_them_kept(self) -> None:
        parameters = ModelParameters(temperature=2, max_tokens=1_000_000, top_p=0, seed=-1)

        assert (parameters.temperature, parameters.max_tokens, parameters.top_p) == (
            2,
            1_000_000,
            0,
        )


class TestSimulatedTool:
    def test_when_call_matches_several_responses_expect_first_match(self) -> None:
        tool = SimulatedTool(
            name="get_order",
            responses=(
                SimulatedToolResponse(arguments={"orderId": "A-1"}, output="shipped"),
                SimulatedToolResponse(arguments={}, output="any order"),
            ),
            default_output="not found",
        )

        assert tool.respond({"orderId": "A-1", "verbose": True}) == "shipped"
        assert tool.respond({"orderId": "B-2"}) == "any order"

    def test_when_call_matches_no_response_expect_default_output(self) -> None:
        tool = SimulatedTool(
            name="get_order",
            responses=(SimulatedToolResponse(arguments={"orderId": "A-1"}, output="shipped"),),
            default_output="not found",
        )

        assert tool.respond({}) == "not found"
        assert tool.respond({"orderId": "B-2"}) == "not found"

    def test_when_call_matches_nothing_and_has_no_default_expect_none(self) -> None:
        tool = SimulatedTool(
            name="get_order",
            responses=(SimulatedToolResponse(arguments={"orderId": "A-1"}, output="shipped"),),
        )

        assert tool.respond({"orderId": "B-2"}) is None

    @pytest.mark.parametrize("name", ["", "with space", "x" * 65, "dotted.name"])
    def test_when_name_is_invalid_expect_validation_error(self, name: str) -> None:
        with pytest.raises(ValidationError, match="must have 1 to 64 letters"):
            SimulatedTool(name=name)

    def test_when_parameters_is_not_a_json_schema_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="parameters is not a valid JSON Schema"):
            SimulatedTool(name="lookup", parameters={"type": "not-a-type"})

    def test_when_output_is_too_long_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="cannot exceed 100000 characters"):
            SimulatedTool(name="lookup", default_output="x" * 100_001)

    def test_when_description_is_empty_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="description must have between 1 and 1024"):
            SimulatedTool(name="lookup", description="")


class TestAgentToolset:
    def test_when_tool_names_repeat_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="names must be unique"):
            AgentToolset(tools=(SimulatedTool(name="lookup"), SimulatedTool(name="lookup")))

    @pytest.mark.parametrize("size", [0, 51])
    def test_when_toolset_size_is_out_of_range_expect_validation_error(self, size: int) -> None:
        with pytest.raises(ValidationError, match="between 1 and 50 tools"):
            AgentToolset(tools=tuple(SimulatedTool(name=f"tool_{index}") for index in range(size)))

    def test_when_tool_is_looked_up_expect_it_by_name(self) -> None:
        lookup = SimulatedTool(name="lookup")
        toolset = AgentToolset(tools=(lookup, SimulatedTool(name="cancel")))

        assert toolset.tool("lookup") is lookup
        assert toolset.tool("missing") is None
        assert toolset.names == ("lookup", "cancel")
