from dataclasses import replace
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation import TargetConfiguration, TargetKind
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCaseDetails,
    EvaluationCaseKind,
)
from evalscore.domain.model.optimizations.prompt_optimization import (
    OptimizationSettings,
    OptimizationStatus,
    PromptOptimization,
)
from evalscore.domain.model.prompts.prompt_reference import PromptRef, PromptSnapshot, PromptSource
from evalscore.domain.model.prompts.prompt_template import PromptMessage, PromptRole
from tests.mothers.evaluations import NOW, a_run, a_trajectory_case
from tests.mothers.prompts import PROMPT_ID

JOB_ID = UUID("00000000-0000-0000-0000-000000000081")
MESSAGES = (PromptMessage(PromptRole.SYSTEM, "Help {{name}} accurately."),)
CANDIDATE = (PromptMessage(PromptRole.SYSTEM, "Give {{name}} a precise answer."),)


def an_optimization(status=OptimizationStatus.PENDING):
    run = a_run()
    run.status = EvaluationRunStatus.COMPLETED
    run.started_at = run.finished_at = NOW
    run.snapshot.target = TargetConfiguration(
        TargetKind.LITELLM,
        "gw",
        "local-model",
        prompt=PromptRef(PromptSource.LOCAL, str(PROMPT_ID), 1),
    )
    run.case_snapshot = tuple(
        replace(
            a_trajectory_case(),
            identifier=UUID(int=100 + i),
            kind=EvaluationCaseKind.SINGLE_TURN,
            input=f"Question {i}",
            expected_steps=(),
            forbidden_steps=(),
            details=EvaluationCaseDetails(variables={"name": "Ada"}),
        )
        for i in range(3)
    )
    run.prompt_snapshot = PromptSnapshot(
        PromptSource.LOCAL, str(PROMPT_ID), 1, NOW, messages=MESSAGES, variables=("name",)
    )
    return PromptOptimization(
        JOB_ID,
        run,
        ("accuracy",),
        tuple(c.identifier for c in run.case_snapshot[:2]),
        OptimizationSettings(1, 2, 42),
        status,
        NOW,
        NOW,
    )
