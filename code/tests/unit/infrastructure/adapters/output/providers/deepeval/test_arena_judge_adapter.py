import json
import re

from deepeval.models import DeepEvalBaseLLM

from evalscore.infrastructure.adapters.output.providers.deepeval.arena_judge_adapter import (
    DeepEvalArenaJudgeAdapter,
)
from tests.mothers.evaluations import a_judge, a_trajectory_case

WINNING_OUTPUT = "ORD-123 ships tomorrow."


class _PreferringJudge(DeepEvalBaseLLM):
    """Picks the masked contestant whose output equals ``preferred``."""

    def __init__(self, preferred: str) -> None:
        self._preferred = preferred
        self.prompts: list[str] = []
        super().__init__("preferring-judge")

    def load_model(self):
        return self

    def generate(self, prompt: str, schema=None) -> str:
        self.prompts.append(prompt)
        name = getattr(schema, "__name__", "")
        if name == "Steps":
            return json.dumps({"steps": ["Compare correctness."]})
        if name == "Winner":
            position = prompt.index(json.dumps(self._preferred)[1:-1])
            masked = [
                match.group(1)
                for match in re.finditer(r'"([A-Z][a-z]+)": "', prompt)
                if match.start() < position
            ]
            return json.dumps({"winner": masked[-1], "reason": "More precise."})
        return json.dumps({"rewritten_reason": "More precise."})

    async def a_generate(self, prompt: str, schema=None) -> str:
        return self.generate(prompt, schema)

    def get_model_name(self) -> str:
        return "preferring-judge"


class _Resolver:
    def __init__(self, judge: DeepEvalBaseLLM) -> None:
        self.judge = judge
        self.requests: list[tuple[str, str]] = []

    def resolve(self, profile: str, model: str) -> DeepEvalBaseLLM:
        self.requests.append((profile, model))
        return self.judge


class TestDeepEvalArenaJudgeAdapter:
    async def test_when_judged_expect_real_name_of_preferred_output(self) -> None:
        resolver = _Resolver(_PreferringJudge(WINNING_OUTPUT))
        adapter = DeepEvalArenaJudgeAdapter(resolver)  # type: ignore[arg-type]
        judge = a_judge()

        winner = await adapter.compare(
            judge,
            "Prefer precise delivery dates",
            a_trajectory_case(),
            {"base": "It ships soon.", "fast": WINNING_OUTPUT, "smart": "Unknown."},
        )

        assert winner == "fast"
        assert resolver.requests == [(judge.profile, judge.model)]
        assert "Prefer precise delivery dates" in resolver.judge.prompts[0]
