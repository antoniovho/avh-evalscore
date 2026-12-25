from dataclasses import replace

from evalscore.domain.model.evaluations.agent_toolset import AgentToolset, SimulatedTool
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    ToolCall,
    TraceStepKind,
)
from evalscore.infrastructure.adapters.output.providers.deepeval.agent_trace import (
    available_tools,
    expected_tools,
    tools_called,
    trace_dict,
)
from tests.mothers.evaluations import (
    a_case_details,
    a_trace,
    a_trajectory_case,
    an_agent_trace,
    an_enriched_trace,
)


class TestToolsCalled:
    def test_when_trace_has_tool_steps_expect_executed_calls_with_parsed_arguments(self) -> None:
        calls = tools_called(an_agent_trace())

        assert [(call.name, call.input_parameters, call.output) for call in calls] == [
            ("get_order", {"orderId": "ORD-123"}, '{"status": "dispatched"}')
        ]

    def test_when_tool_step_failed_expect_error_as_output(self) -> None:
        calls = tools_called(an_enriched_trace())

        assert calls[0].output == {"error": "order service timed out"}

    def test_when_trace_has_no_tool_steps_expect_model_requested_calls(self) -> None:
        trace = EvaluationTrace(
            steps=tuple(
                replace(step, tool_calls=(ToolCall(name="refund", arguments="not json"),))
                for step in an_enriched_trace().steps
                if step.kind is TraceStepKind.MODEL
            )
        )

        calls = tools_called(trace)

        assert [(call.name, call.input_parameters) for call in calls] == [
            ("refund", {"arguments": "not json"})
        ]


class TestExpectedTools:
    def test_when_case_defines_expected_tools_expect_names_and_optional_arguments(self) -> None:
        case = replace(a_trajectory_case(), details=a_case_details())

        tools = expected_tools(case)

        assert [(tool.name, tool.input_parameters) for tool in tools] == [
            ("get_order", {"orderId": "ORD-123"}),
            ("notify_customer", None),
        ]


class TestAvailableTools:
    def test_when_target_has_toolset_expect_its_tools_with_schema(self) -> None:
        toolset = AgentToolset(
            tools=(
                SimulatedTool(name="get_order", description="Find an order.", default_output="{}"),
            )
        )

        tools = available_tools(toolset, a_trace())

        assert [(tool.name, tool.description) for tool in tools] == [
            ("get_order", "Find an order.")
        ]

    def test_when_target_has_no_toolset_expect_distinct_traced_tools(self) -> None:
        trace = EvaluationTrace(steps=a_trace().steps * 2)

        tools = available_tools(None, trace)

        assert [tool.name for tool in tools] == ["get_order"]


class TestTraceDict:
    def test_when_trace_has_agent_root_expect_nested_spans_with_assistant_text(self) -> None:
        tree = trace_dict(an_agent_trace(), "Where is ORD-123?", "ORD-123 is dispatched.")

        assert (tree["name"], tree["type"]) == ("agent", "agent")
        assert [(span["type"], span["name"]) for span in tree["children"]] == [
            ("llm", "model-1"),
            ("tool", "get_order"),
            ("llm", "model-2"),
        ]
        first, tool, last = tree["children"]
        assert first["tools_called"] == [
            {"name": "get_order", "input_parameters": {"orderId": "ORD-123"}}
        ]
        assert tool["input"] == {"orderId": "ORD-123"}
        assert (first["output"], last["output"]) == (None, "ORD-123 is dispatched.")

    def test_when_trace_has_no_agent_root_expect_synthesized_root_with_nested_children(
        self,
    ) -> None:
        tree = trace_dict(an_enriched_trace(), "Where is my order?", "Dispatched.")

        assert (tree["type"], tree["input"], tree["output"]) == (
            "agent",
            "Where is my order?",
            "Dispatched.",
        )
        (model,) = tree["children"]
        assert model["output"] == '{"choices": []}'
        assert [child["error"] for child in model["children"]] == ["order service timed out"]
