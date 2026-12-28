"""GEPA integration using Evalscore target execution and weighted scorecard semantics."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any
from uuid import UUID

from deepeval.dataset import Golden
from deepeval.evaluate.configs import AsyncConfig
from deepeval.metrics import BaseMetric
from deepeval.optimizer import PromptOptimizer
from deepeval.optimizer.algorithms import GEPA
from deepeval.optimizer.configs import DisplayConfig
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

    def __init__(self, read: Callable[[str, str], tuple[float, bool, str]]) -> None:
        self.read = read
        self.threshold = 0.5
        self.async_mode = True
        self.strict_mode = False
        self.verbose_mode = False
        self.include_reason = True
        self.evaluation_model = "evalscore-scorecard"

    def measure(self, test_case, *args, **kwargs) -> float:
        actual_output = test_case.actual_output
        if actual_output is None:
            actual_output = ""
        score, success, reason = self.read(test_case.input, actual_output)
        self.score = score
        self.success = success
        self.reason = reason
        return score

    async def a_measure(self, test_case, *args, **kwargs) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return bool(self.success)

    @property
    def __name__(self) -> str:
        return "Evalscore weighted scorecard"


def _messages(prompt: Prompt) -> tuple[PromptMessage, ...]:
    if not prompt.messages_template:
        raise ValueError("GEPA must preserve the messages prompt format")
    return tuple(PromptMessage(PromptRole(m.role), m.content) for m in prompt.messages_template)


@dataclass
class _OptimizationContext:
    job: PromptOptimization
    source: Any
    evaluation: Any
    cases: dict[UUID, Any]
    evidence: dict[tuple[str, str], tuple[float, bool, str]]
    cancellation: asyncio.Event


class DeepEvalPromptOptimizerAdapter(PromptOptimizerPort):
    def __init__(
        self,
        judges: JudgeModelResolver,
        targets: TargetInvokerResolverPort,
        engine: EvaluationEnginePort,
    ) -> None:
        self._judges, self._targets, self._engine = judges, targets, engine

    def _context(self, job: PromptOptimization) -> tuple[_OptimizationContext, Any]:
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
        return (
            _OptimizationContext(
                job=job,
                source=source,
                evaluation=evaluation,
                cases=cases,
                evidence={},
                cancellation=asyncio.Event(),
            ),
            model,
        )

    @staticmethod
    def _candidate_messages(
        job: PromptOptimization, prompt: Prompt
    ) -> tuple[PromptMessage, ...] | None:
        try:
            messages = _messages(prompt)
            job.validate_candidate(messages)
        except (ValidationError, ValueError):
            return None
        return messages

    async def _score_candidate(
        self, context: _OptimizationContext, messages: tuple[PromptMessage, ...], golden: Golden
    ) -> str:
        metadata = golden.additional_metadata
        if metadata is None or "case_id" not in metadata:
            raise ValueError("GEPA golden is missing the Evalscore case identifier")
        case = context.cases[UUID(metadata["case_id"])]
        snapshot = replace(
            context.source.prompt_snapshot,
            messages=messages,
            variables=template_variables(messages),
            content_sha256=messages_sha256(messages),
        )
        invocation = await self._targets.resolve(context.evaluation).invoke(
            context.evaluation, case, context.cancellation, prompt=snapshot
        )
        result = await self._engine.evaluate(
            context.job.identifier, context.evaluation, case, invocation, 1, context.cancellation
        )
        if result.status is EvaluationResultStatus.ERROR or result.score is None:
            raise RuntimeError("candidate scoring failed")
        context.evidence.clear()
        context.evidence[(golden.input, invocation.output)] = (
            result.score
            if result.trajectory_check is None or result.trajectory_check.passed
            else 0.0,
            bool(result.passed),
            "\n".join(
                f"{m.metric_id}: score={m.score}, passed={m.passed}; {m.reasoning or ''}"
                for m in result.metric_scores
            ),
        )
        return invocation.output

    def _callback(self, context: _OptimizationContext) -> Callable:
        async def callback(prompt: Prompt, golden: Golden) -> str:
            if context.cancellation.is_set():
                raise asyncio.CancelledError
            messages = self._candidate_messages(context.job, prompt)
            if messages is None:
                output = "Candidate rejected: invalid messages or changed template variables."
                context.evidence.clear()
                context.evidence[(golden.input, output)] = (0.0, False, output)
                return output
            return await self._score_candidate(context, messages, golden)

        return callback

    def _optimizer(
        self,
        job: PromptOptimization,
        model: Any,
        callback: Callable,
        metric: BaseMetric,
        case_count: int,
    ) -> tuple[PromptOptimizer, GEPA]:
        algorithm = GEPA(
            iterations=job.settings.iterations,
            random_seed=job.settings.random_seed,
            pareto_size=max(1, min(3, case_count - 1)),
            minibatch_size=min(8, case_count),
            reflection_model=model,
            mutation_model=model,
        )
        optimizer = PromptOptimizer(
            model_callback=callback,
            metrics=[metric],
            optimizer_model=model,
            algorithm=algorithm,
            async_config=AsyncConfig(run_async=True, max_concurrent=1),
            display_config=DisplayConfig(show_indicator=False, announce_ties=False),
        )
        return optimizer, algorithm

    @staticmethod
    def _goldens(cases: dict[UUID, Any]) -> list[Golden]:
        return [
            Golden(
                input=_input_for_case(case),
                expected_output=case.expected_output,
                additional_metadata={"case_id": str(case.identifier)},
                multimodal=False,
            )
            for case in cases.values()
        ]

    @staticmethod
    def _candidate_list(
        job: PromptOptimization, optimizer: PromptOptimizer, best: Prompt
    ) -> tuple[tuple[PromptMessage, ...], ...]:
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

    async def optimize(self, job: PromptOptimization) -> tuple[tuple[PromptMessage, ...], ...]:
        context, model = self._context(job)
        metric = _ScorecardMetric(lambda input_text, output: context.evidence[(input_text, output)])
        callback = self._callback(context)
        optimizer, algorithm = self._optimizer(job, model, callback, metric, len(context.cases))
        # DeepEval's error progress callback prints exception bodies even with its
        # indicator disabled. Worker failures are instead reported through safe job errors.
        algorithm.status_callback = None
        base = Prompt(
            messages_template=[
                DeepEvalPromptMessage(role=m.role.value, content=m.content)
                for m in job.base_messages
            ]
        )
        goldens = self._goldens(context.cases)
        try:
            best = await optimizer.a_optimize(prompt=base, goldens=goldens)
        finally:
            context.cancellation.set()
        return self._candidate_list(job, optimizer, best)
