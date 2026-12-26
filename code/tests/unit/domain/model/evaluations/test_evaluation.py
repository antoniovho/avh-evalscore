import pytest

from evalscore.domain.model.evaluations.agent_toolset import (
    AgentToolset,
    ModelParameters,
    SimulatedTool,
)
from evalscore.domain.model.evaluations.evaluation import (
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_reference import PromptRef, PromptSource


class TestTargetConfiguration:
    def test_when_litellm_target_has_no_model_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="requires a model"):
            TargetConfiguration(kind=TargetKind.LITELLM, profile="openai")

    def test_when_http_target_has_model_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="cannot define a model"):
            TargetConfiguration(kind=TargetKind.HTTP, profile="agent-api", model="ignored")

    @pytest.mark.parametrize("kind", [TargetKind.HTTP, TargetKind.AILLM_RUNTIME])
    def test_when_non_litellm_target_defines_toolset_expect_validation_error(
        self, kind: TargetKind
    ) -> None:
        model = None if kind is TargetKind.HTTP else "agent"

        with pytest.raises(ValidationError, match="cannot define parameters, toolset"):
            TargetConfiguration(
                kind=kind,
                profile="runtime",
                model=model,
                toolset=AgentToolset(tools=(SimulatedTool(name="lookup"),)),
            )

    def test_when_non_litellm_target_changes_max_agent_turns_expect_validation_error(
        self,
    ) -> None:
        with pytest.raises(ValidationError, match="cannot define parameters, toolset"):
            TargetConfiguration(kind=TargetKind.HTTP, profile="runtime", max_agent_turns=3)

    def test_when_non_litellm_target_defines_prompt_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="maxAgentTurns or prompt"):
            TargetConfiguration(
                kind=TargetKind.HTTP,
                profile="agent-api",
                prompt=PromptRef(source=PromptSource.LITELLM, prompt_id="support-agent"),
            )

    @pytest.mark.parametrize("turns", [0, 21])
    def test_when_max_agent_turns_is_out_of_range_expect_validation_error(self, turns: int) -> None:
        with pytest.raises(ValidationError, match="maxAgentTurns must be between 1 and 20"):
            TargetConfiguration(
                kind=TargetKind.LITELLM, profile="gw", model="m", max_agent_turns=turns
            )

    def test_when_litellm_target_has_toolset_expect_it_runs_as_agent(self) -> None:
        target = TargetConfiguration(
            kind=TargetKind.LITELLM,
            profile="gw",
            model="m",
            parameters=ModelParameters(temperature=0, seed=7),
            toolset=AgentToolset(tools=(SimulatedTool(name="lookup"),)),
            max_agent_turns=20,
        )

        assert target.runs_as_agent
        assert not TargetConfiguration(
            kind=TargetKind.LITELLM, profile="gw", model="m"
        ).runs_as_agent
