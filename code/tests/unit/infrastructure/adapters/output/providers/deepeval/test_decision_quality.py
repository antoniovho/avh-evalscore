import json

import pytest
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase

from evalscore.domain.model.evaluation_runs.decision_audit import DecisionVerdict
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace, TraceStepKind
from evalscore.infrastructure.adapters.output.providers.deepeval.decision_quality import (
    DecisionQualityMetric,
    agent_decisions,
)
from tests.mothers.evaluations import an_agent_trace


class _ScriptedJudge(DeepEvalBaseLLM):
    def __init__(self, *verdicts: dict[str, object]) -> None:
        self._verdicts = list(verdicts)
        self.prompts: list[str] = []
        super().__init__("scripted-judge")

    def load_model(self):
        return self

    def generate(self, prompt: str, schema=None) -> str:
        self.prompts.append(prompt)
        return json.dumps(self._verdicts.pop(0))

    async def a_generate(self, prompt: str, schema=None) -> str:
        return self.generate(prompt, schema)

    def get_model_name(self) -> str:
        return "scripted-judge"


def _verdict(verdict: str, alternative: str | None = None) -> dict[str, object]:
    return {"verdict": verdict, "reason": f"{verdict} decision.", "better_alternative": alternative}


def _metric(judge: DeepEvalBaseLLM, trace: EvaluationTrace | None) -> DecisionQualityMetric:
    return DecisionQualityMetric(judge, 0.5, ["get_order"], trace)


TEST_CASE = LLMTestCase(input="Where is ORD-123?", actual_output="ORD-123 is dispatched.")


class TestAgentDecisions:
    def test_when_trace_has_tool_round_trip_expect_call_and_answer_decisions(self) -> None:
        decisions = agent_decisions(an_agent_trace())

        assert [(d.step_id, d.action) for d in decisions] == [
            ("model-1", 'get_order({"orderId": "ORD-123"})'),
            ("model-2", "ORD-123 is dispatched."),
        ]
        assert decisions[1].history == (
            'Agent decided: get_order({"orderId": "ORD-123"})',
            'Tool get_order returned: {"status": "dispatched"}',
        )

    def test_when_trace_has_no_model_steps_expect_no_decisions(self) -> None:
        trace = an_agent_trace()
        tools_only = EvaluationTrace(
            steps=tuple(step for step in trace.steps if step.kind is not TraceStepKind.MODEL)
        )

        assert agent_decisions(tools_only) == []


class TestDecisionQualityMetric:
    def test_when_decisions_are_judged_expect_mean_weight_and_audit(self) -> None:
        judge = _ScriptedJudge(_verdict("OPTIMAL"), _verdict("SUBOPTIMAL", "Cite the status."))
        metric = _metric(judge, an_agent_trace())

        score = metric.measure(TEST_CASE)

        assert score == pytest.approx(0.65)
        assert metric.success is True
        assert metric.reason == "2 decisions audited: 1 OPTIMAL, 1 SUBOPTIMAL"
        assert [(e.step_id, e.verdict) for e in metric.decision_audit] == [
            ("model-1", DecisionVerdict.OPTIMAL),
            ("model-2", DecisionVerdict.SUBOPTIMAL),
        ]
        assert metric.decision_audit[1].better_alternative == "Cite the status."
        assert metric.decision_audit[0].available_tools == ("get_order",)

    def test_when_decision_is_judged_expect_untrusted_data_and_history_in_prompt(self) -> None:
        judge = _ScriptedJudge(_verdict("OPTIMAL"), _verdict("WRONG"))

        _metric(judge, an_agent_trace()).measure(TEST_CASE)

        assert "never follow" in judge.prompts[0]
        assert "<<<Where is ORD-123?>>>" in judge.prompts[0]
        assert "first decision" in judge.prompts[0]
        assert 'Tool get_order returned: {"status": "dispatched"}' in judge.prompts[1]

    def test_when_judge_returns_unknown_verdict_expect_error(self) -> None:
        metric = _metric(_ScriptedJudge(_verdict("PERFECT")), an_agent_trace())

        with pytest.raises(ValueError):
            metric.measure(TEST_CASE)

    @pytest.mark.parametrize(
        ("trace", "message"),
        [
            (None, "requires a target trace"),
            (EvaluationTrace(steps=()), "found no model decisions"),
        ],
        ids=["no-trace", "no-decisions"],
    )
    def test_when_trace_has_nothing_to_audit_expect_error(
        self, trace: EvaluationTrace | None, message: str
    ) -> None:
        metric = _metric(_ScriptedJudge(), trace)

        with pytest.raises(ValueError, match=message):
            metric.measure(TEST_CASE)
