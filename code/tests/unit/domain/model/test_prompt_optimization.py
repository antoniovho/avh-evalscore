import pytest

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.optimizations.prompt_optimization import (
    OptimizationSettings,
    OptimizationStatus,
)
from evalscore.domain.model.prompts.prompt_template import PromptMessage, PromptRole
from tests.mothers.evaluations import NOW
from tests.mothers.optimizations import CANDIDATE, MESSAGES, an_optimization


@pytest.mark.parametrize(
    "field,value",
    [
        ("iterations", 0),
        ("iterations", 11),
        ("iterations", True),
        ("iterations", 1.1),
        ("max_candidates", 0),
        ("max_candidates", 6),
        ("random_seed", -1),
        ("random_seed", 2147483648),
    ],
)
def test_invalid_budgets_are_rejected(field, value):
    with pytest.raises(ValidationError):
        OptimizationSettings(**{field: value})


def test_completion_preserves_candidate_order_and_reports_unchanged_base():
    job = an_optimization(OptimizationStatus.RUNNING)
    job.complete((CANDIDATE, MESSAGES), NOW)
    assert job.status is OptimizationStatus.COMPLETED
    assert job.candidate_versions == (1, 2)
    assert job.changed_from_base == (True, False)


@pytest.mark.parametrize(
    "candidates", [(), (CANDIDATE,) * 3, ((PromptMessage(PromptRole.SYSTEM, "lost variables"),),)]
)
def test_invalid_candidates_are_rejected(candidates):
    with pytest.raises(ValidationError):
        an_optimization(OptimizationStatus.RUNNING).complete(candidates, NOW)


def test_pending_job_cannot_complete():
    with pytest.raises(ValidationError):
        an_optimization().complete((CANDIDATE,), NOW)


def test_missing_prompt_messages_are_rejected():
    job = an_optimization()
    job.source_run.prompt_snapshot = None
    with pytest.raises(ValidationError):
        job.validate_candidate(MESSAGES)


def test_failure_records_terminal_state():
    job = an_optimization(OptimizationStatus.RUNNING)
    job.fail("deadline", NOW)
    assert job.status is OptimizationStatus.FAILED
    assert job.error == "deadline"
