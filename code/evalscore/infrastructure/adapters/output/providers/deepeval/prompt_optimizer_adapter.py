"""GEPA integration using Evalscore target execution and weighted scorecard semantics."""

import asyncio
from collections.abc import Callable
from dataclasses import replace
from uuid import UUID

from deepeval.dataset import Golden
from deepeval.metrics import BaseMetric
from deepeval.optimizer import PromptOptimizer
from deepeval.optimizer.algorithms import GEPA
from deepeval.optimizer.configs import AsyncConfig, DisplayConfig
from deepeval.prompt import Prompt
from deepeval.prompt.api import PromptMessage as DeepEvalPromptMessage

from evalscore.application.ports.output.providers.evaluation_engine_port import EvaluationEnginePort
from evalscore.application.ports.output.providers.prompt_optimizer_port import PromptOptimizerPort
from evalscore.application.ports.output.providers.target_invoker_resolver_port import (
    TargetInvokerResolverPort,
)
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResultStatus
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.optimizations.prompt_optimization import PromptOptimization
from evalscore.domain.model.prompts.prompt_template import (
    PromptMessage,
    PromptRole,
    messages_sha256,
    template_variables,
)
from evalscore.infrastructure.adapters.output.providers.common.messages import _input_for_case
from evalscore.infrastructure.adapters.output.providers.deepeval.judge_models import (
    JudgeModelResolver,
)


class _ScorecardMetric(BaseMetric):
    """Expose the already evaluated weighted score and per-metric feedback to GEPA.

    DeepEval clones metrics by constructor parameters; retaining the read callback
    preserves the shared evidence without copying clients or mutable judge instances.
    """

    def __init__(self, read: Callable) -> None:
        self.read = read
        self.threshold = 0.5
        self.async_mode = True
        self.strict_mode = False
        self.verbose_mode = False
        self.include_reason = True
        self.evaluation_model = "evalscore-scorecard"

    def measure(self, test_case, *args, **kwargs) -> float:
        self.score, self.success, self.reason = self.read(test_case.input, test_case.actual_output)
        return self.score

    async def a_measure(self, test_case, *args, **kwargs) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return self.success

    @property
    def __name__(self) -> str:
        return "Evalscore weighted scorecard"


def _messages(prompt: Prompt) -> tuple[PromptMessage, ...]:
    if not prompt.messages_template:
        raise ValueError("GEPA must preserve the messages prompt format")
    return tuple(PromptMessage(PromptRole(m.role), m.content) for m in prompt.messages_template)


class DeepEvalPromptOptimizerAdapter(PromptOptimizerPort):
    def __init__(
        self,
        judges: JudgeModelResolver,
        targets: TargetInvokerResolverPort,
        engine: EvaluationEnginePort,
    ) -> None:
        self._judges, self._targets, self._engine = judges, targets, engine

    async def optimize(self, job: PromptOptimization) -> tuple[tuple[PromptMessage, ...], ...]:
        source = job.source_run
        judge = source.snapshot.scorecard.judge
        if judge is None or source.prompt_snapshot is None:
            raise ValueError("optimization requires pinned prompt and judge")
        model = self._judges.resolve(judge.profile, judge.model)
        evaluation = replace(
            source.snapshot,
            scorecard=replace(
                source.snapshot.scorecard,
                metrics=tuple(
                    m for m in source.snapshot.scorecard.metrics if m.identifier in job.metric_ids
                ),
            ),
        )
        cases = {
            case.identifier: case
            for case in source.case_snapshot
            if case.identifier in job.training_case_ids
        }
        evidence: dict[tuple[str, str], tuple[float, bool, str]] = {}
        cancellation = asyncio.Event()

        async def callback(prompt: Prompt, golden: Golden) -> str:
            if cancellation.is_set():
                raise asyncio.CancelledError
            try:
                messages = _messages(prompt)
                job.validate_candidate(messages)
            except (ValidationError, ValueError):
                output = "Candidate rejected: invalid messages or changed template variables."
                evidence.clear()
                evidence[(golden.input, output)] = (0.0, False, output)
                return output
            case = cases[UUID(golden.additional_metadata["case_id"])]
            snapshot = replace(
                source.prompt_snapshot,
                messages=messages,
                variables=template_variables(messages),
                content_sha256=messages_sha256(messages),
            )
            invocation = await self._targets.resolve(evaluation).invoke(
                evaluation, case, cancellation, prompt=snapshot
            )
            result = await self._engine.evaluate(
                job.identifier, evaluation, case, invocation, 1, cancellation
            )
            if result.status is EvaluationResultStatus.ERROR or result.score is None:
                raise RuntimeError("candidate scoring failed")
            # max_concurrent=1 bounds provider work and makes this one-entry cache safe.
            evidence.clear()
            evidence[(golden.input, invocation.output)] = (
                result.score
                if result.trajectory_check is None or result.trajectory_check.passed
                else 0.0,
                result.passed,
                "\n".join(
                    f"{m.metric_id}: score={m.score}, passed={m.passed}; {m.reasoning or ''}"
                    for m in result.metric_scores
                ),
            )
            return invocation.output

        metric = _ScorecardMetric(lambda input_text, output: evidence[(input_text, output)])
        algorithm = GEPA(
            iterations=job.settings.iterations,
            random_seed=job.settings.random_seed,
            pareto_size=max(1, min(3, len(cases) - 1)),
            minibatch_size=min(8, len(cases)),
            reflection_model=model,
            mutation_model=model,
        )
        optimizer = PromptOptimizer(
            model_callback=callback,
            metrics=[metric],
            optimizer_model=model,
            algorithm=algorithm,
            async_config=AsyncConfig(run_async=True, max_concurrent=1),
            display_config=DisplayConfig(show_indicator=False),
        )
        # DeepEval's error progress callback prints exception bodies even with its
        # indicator disabled. Worker failures are instead reported through safe job errors.
        algorithm.status_callback = None
        base = Prompt(
            messages_template=[
                DeepEvalPromptMessage(role=m.role.value, content=m.content)
                for m in job.base_messages
            ]
        )
        goldens = [
            Golden(
                input=_input_for_case(case),
                expected_output=case.expected_output,
                additional_metadata={"case_id": str(case.identifier)},
            )
            for case in cases.values()
        ]
        try:
            best = await optimizer.a_optimize(prompt=base, goldens=goldens)
        finally:
            cancellation.set()
        candidates = [best]
        report = optimizer.optimization_report
        if report is not None:
            for accepted in reversed(report.accepted_iterations):
                config = report.prompt_configurations[accepted.child]
                candidates.extend(config.prompts.values())
        unique: list[tuple[PromptMessage, ...]] = []
        for prompt in candidates:
            try:
                messages = _messages(prompt)
                job.validate_candidate(messages)
            except (ValidationError, ValueError):
                continue
            if messages not in unique:
                unique.append(messages)
            if len(unique) == job.settings.max_candidates:
                break
        return tuple(unique) or (job.base_messages,)
