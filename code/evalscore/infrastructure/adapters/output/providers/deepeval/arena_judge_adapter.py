"""Pairwise judge comparison of variant outputs through DeepEval Arena G-Eval."""

import asyncio
from collections.abc import Mapping

from deepeval.metrics import ArenaGEval
from deepeval.test_case import ArenaTestCase, Contestant, LLMTestCase, SingleTurnParams

from evalscore.application.ports.output.providers.arena_judge_port import ArenaJudgePort
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.evaluations.scorecard import JudgeConfiguration
from evalscore.infrastructure.adapters.output.providers.common.messages import _input_for_case
from evalscore.infrastructure.adapters.output.providers.deepeval.judge_models import (
    JudgeModelResolver,
)


class DeepEvalArenaJudgeAdapter(ArenaJudgePort):
    """Ask the configured judge which contestant output best meets the criteria."""

    def __init__(self, judges: JudgeModelResolver) -> None:
        self._judges = judges

    async def compare(
        self,
        judge: JudgeConfiguration,
        criteria: str,
        evaluation_case: EvaluationCase,
        outputs: Mapping[str, str],
    ) -> str:
        params = [SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT]
        if evaluation_case.expected_output is not None:
            params.append(SingleTurnParams.EXPECTED_OUTPUT)
        case_input = _input_for_case(evaluation_case)
        metric = ArenaGEval(
            name="Arena",
            evaluation_params=params,
            criteria=criteria,
            model=self._judges.resolve(judge.profile, judge.model),
            async_mode=False,
        )
        test_case = ArenaTestCase(
            contestants=[
                Contestant(
                    name=name,
                    test_case=LLMTestCase(
                        input=case_input,
                        actual_output=output,
                        expected_output=evaluation_case.expected_output,
                    ),
                )
                for name, output in outputs.items()
            ]
        )
        winner = await asyncio.to_thread(metric.measure, test_case, _show_indicator=False)
        if winner not in outputs:
            raise RuntimeError("the arena judge returned an unknown contestant")
        return winner
