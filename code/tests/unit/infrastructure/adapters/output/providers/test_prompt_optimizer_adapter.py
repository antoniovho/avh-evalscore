"""Exercise the installed GEPA implementation with deterministic provider doubles."""

from dataclasses import replace
from unittest.mock import AsyncMock, Mock

import pytest
from deepeval.metrics.utils import copy_metrics
from deepeval.models import DeepEvalBaseLLM
from deepeval.prompt import Prompt
from deepeval.test_case import LLMTestCase

from evalscore.domain.model.prompts.prompt_template import PromptMessage, PromptRole
from evalscore.domain.model.traces.evaluation_trace import TargetInvocationResult
from evalscore.infrastructure.adapters.output.providers.deepeval.prompt_optimizer_adapter import (
    DeepEvalPromptOptimizerAdapter,
    _messages,
    _ScorecardMetric,
)
from tests.mothers.evaluations import a_deterministic_metric
from tests.mothers.experiments import a_failed_attempt, a_scored_result
from tests.mothers.optimizations import CANDIDATE, MESSAGES, an_optimization


class OptimizerModel(DeepEvalBaseLLM):
    def __init__(self, messages=CANDIDATE):
        self.messages = messages
        self.schemas = []
        super().__init__("test-optimizer")

    def load_model(self):
        return self

    def get_model_name(self):
        return "test-optimizer"

    def generate(self, prompt, schema=None):
        raise AssertionError("GEPA must use the async model")

    async def a_generate(self, prompt, schema=None):
        self.schemas.append(schema.__name__)
        if schema.__name__ == "ScorerDiagnosisSchema":
            return schema(failures="Inaccurate", successes="", analysis="Use a precise answer")
        return schema(
            thought_process="test fixture",
            revised_prompt=[{"role": m.role.value, "content": m.content} for m in self.messages],
        )


@pytest.mark.parametrize("unchanged", [False, True])
async def test_real_gepa_preserves_configured_judge_target_cases_and_evidence(unchanged):
    job = an_optimization()
    model = OptimizerModel(MESSAGES if unchanged else CANDIDATE)
    judges = Mock(resolve=Mock(return_value=model))
    target = AsyncMock()

    async def invoke(evaluation, case, cancellation, *, prompt):
        assert prompt.variables == ("name",)
        assert case.identifier in job.training_case_ids
        return TargetInvocationResult("improved" if prompt.messages == CANDIDATE else "base")

    target.invoke.side_effect = invoke
    targets = Mock(resolve=Mock(return_value=target))
    engine = AsyncMock()

    async def evaluate(run_id, evaluation, case, invocation, attempt, cancellation):
        assert evaluation.scorecard == job.source_run.snapshot.scorecard
        return a_scored_result(
            0.9 if invocation.output == "improved" else 0.1, case_id=case.identifier
        )

    engine.evaluate.side_effect = evaluate
    candidates = await DeepEvalPromptOptimizerAdapter(judges, targets, engine).optimize(job)
    assert candidates == ((MESSAGES if unchanged else CANDIDATE),)
    judges.resolve.assert_called_once_with(
        job.source_run.snapshot.scorecard.judge.profile,
        job.source_run.snapshot.scorecard.judge.model,
    )
    assert {"ScorerDiagnosisSchema", "RewriterSchema"} <= set(model.schemas)
    assert target.invoke.await_count >= 3
    assert job.source_run.prompt_snapshot.messages == MESSAGES


@pytest.mark.parametrize("missing", ["judge", "prompt"])
async def test_missing_snapshot_configuration_fails_before_provider(missing):
    job = an_optimization()
    if missing == "prompt":
        job.source_run.prompt_snapshot = None
    else:
        job.source_run.snapshot.scorecard = replace(
            job.source_run.snapshot.scorecard,
            metrics=(a_deterministic_metric(),),
            judge=None,
        )
    judges = Mock()
    with pytest.raises(ValueError):
        await DeepEvalPromptOptimizerAdapter(judges, Mock(), AsyncMock()).optimize(job)
    judges.resolve.assert_not_called()


async def test_scoring_error_is_not_treated_as_low_quality_candidate():
    job = an_optimization()
    engine = AsyncMock(evaluate=AsyncMock(return_value=a_failed_attempt()))
    target = AsyncMock(invoke=AsyncMock(return_value=TargetInvocationResult("output")))
    adapter = DeepEvalPromptOptimizerAdapter(
        Mock(resolve=Mock(return_value=OptimizerModel())),
        Mock(resolve=Mock(return_value=target)),
        engine,
    )
    with pytest.raises(RuntimeError, match="scoring failed"):
        await adapter.optimize(job)


def test_scorecard_bridge_survives_deepeval_metric_cloning():
    metric = _ScorecardMetric(lambda i, o: (0.25, False, "accuracy failed"))
    clone = copy_metrics([metric])[0]
    assert clone.measure(LLMTestCase(input="q", actual_output="a")) == 0.25
    assert not clone.is_successful()
    assert clone.reason == "accuracy failed"
    assert clone.__name__ == "Evalscore weighted scorecard"


def test_text_only_candidate_is_rejected():
    with pytest.raises(ValueError):
        _messages(Prompt(text_template="unexpected"))


async def test_invalid_mutation_is_never_invoked_or_published():
    job = an_optimization()
    model = OptimizerModel((PromptMessage(PromptRole.SYSTEM, "Use {{unexpected}}."),))
    target = AsyncMock(invoke=AsyncMock(return_value=TargetInvocationResult("base")))
    engine = AsyncMock(evaluate=AsyncMock(return_value=a_scored_result(0.0)))
    adapter = DeepEvalPromptOptimizerAdapter(
        Mock(resolve=Mock(return_value=model)), Mock(resolve=Mock(return_value=target)), engine
    )
    assert await adapter.optimize(job) == (MESSAGES,)
    assert all(call.kwargs["prompt"].messages == MESSAGES for call in target.invoke.call_args_list)


async def test_provider_error_body_is_not_printed_by_gepa(capsys):
    target = AsyncMock(invoke=AsyncMock(side_effect=RuntimeError("SECRET provider body")))
    adapter = DeepEvalPromptOptimizerAdapter(
        Mock(resolve=Mock(return_value=OptimizerModel())),
        Mock(resolve=Mock(return_value=target)),
        AsyncMock(),
    )
    with pytest.raises(RuntimeError):
        await adapter.optimize(an_optimization())
    captured = capsys.readouterr()
    assert "SECRET" not in captured.out + captured.err
