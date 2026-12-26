from dataclasses import replace

import pytest

from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.experiments.experiment import (
    ArenaMatch,
    ArenaStatus,
    ExperimentStatus,
)
from tests.mothers.evaluations import NOW
from tests.mothers.experiments import CASE_A, a_variant, an_experiment

LATER = NOW.replace(hour=13)


class TestExperimentStatus:
    def test_when_a_run_is_pending_expect_running(self) -> None:
        experiment = an_experiment(
            a_variant("base"), a_variant("fast", EvaluationRunStatus.RUNNING)
        )

        assert experiment.status is ExperimentStatus.RUNNING
        assert not experiment.runs_finished

    def test_when_runs_finished_but_arena_is_pending_expect_running(self) -> None:
        experiment = an_experiment(
            arena_criteria="Prefer concise", arena_status=ArenaStatus.PENDING
        )

        assert experiment.runs_finished
        assert experiment.status is ExperimentStatus.RUNNING

    @pytest.mark.parametrize("status", [EvaluationRunStatus.FAILED, EvaluationRunStatus.CANCELLED])
    def test_when_a_run_did_not_complete_expect_failed(self, status) -> None:
        experiment = an_experiment(a_variant("base"), a_variant("fast", status))

        assert experiment.status is ExperimentStatus.FAILED

    def test_when_the_arena_failed_expect_failed(self) -> None:
        experiment = an_experiment(arena_criteria="Prefer concise", arena_status=ArenaStatus.FAILED)

        assert experiment.status is ExperimentStatus.FAILED

    def test_when_every_run_completed_expect_completed(self) -> None:
        assert an_experiment().status is ExperimentStatus.COMPLETED


class TestExperimentArena:
    def test_when_arena_is_judged_expect_matches_stored(self) -> None:
        experiment = an_experiment(
            arena_criteria="Prefer concise", arena_status=ArenaStatus.PENDING
        )
        match = ArenaMatch(case_id=CASE_A, contestants=("base", "fast"), winner="fast")

        experiment.start_arena(NOW)
        experiment.complete_arena((match,), LATER)

        assert experiment.arena_status is ArenaStatus.COMPLETED
        assert experiment.arena_matches == (match,)
        assert experiment.updated_at == LATER

    def test_when_a_match_involves_an_unknown_variant_expect_validation_error(self) -> None:
        experiment = an_experiment(
            arena_criteria="Prefer concise", arena_status=ArenaStatus.RUNNING
        )
        match = ArenaMatch(case_id=CASE_A, contestants=("base", "ghost"), winner="ghost")

        with pytest.raises(ValidationError, match="only involve experiment variants"):
            experiment.complete_arena((match,), LATER)

    def test_when_arena_fails_expect_error_truncated(self) -> None:
        experiment = an_experiment(
            arena_criteria="Prefer concise", arena_status=ArenaStatus.RUNNING
        )

        experiment.fail_arena("x" * 6000, LATER)

        assert experiment.arena_status is ArenaStatus.FAILED
        assert len(experiment.arena_error) == 5000

    def test_when_arena_was_not_requested_expect_it_cannot_start(self) -> None:
        with pytest.raises(ValidationError, match="arena must be PENDING"):
            an_experiment().start_arena(NOW)

    def test_when_arena_already_completed_expect_it_cannot_fail(self) -> None:
        experiment = an_experiment(
            arena_criteria="Prefer concise", arena_status=ArenaStatus.COMPLETED
        )

        with pytest.raises(ValidationError, match="cannot fail an arena"):
            experiment.fail_arena("late", LATER)


class TestArenaMatch:
    @pytest.mark.parametrize(
        ("contestants", "winner"), [(("base", "base"), "base"), (("base", "fast"), "smart")]
    )
    def test_when_match_is_inconsistent_expect_validation_error(self, contestants, winner) -> None:
        with pytest.raises(ValidationError, match="two distinct contestants"):
            ArenaMatch(case_id=CASE_A, contestants=contestants, winner=winner)


class TestExperimentValidation:
    @pytest.mark.parametrize(
        ("changes", "message"),
        [
            ({"name": " "}, "experiment name"),
            ({"description": "x" * 5001}, "experiment description"),
            ({"variants": (a_variant("base"),)}, "between 2 and 10 variants"),
            ({"variants": (a_variant("base"), a_variant("base"))}, "unique"),
            ({"baseline_variant": "smart"}, "baseline variant"),
            ({"repetitions": 11}, "repetitions"),
            ({"arena_criteria": "Prefer concise"}, "inconsistent"),
            ({"arena_status": ArenaStatus.PENDING}, "inconsistent"),
        ],
    )
    def test_when_invalid_expect_validation_error(self, changes, message) -> None:
        with pytest.raises(ValidationError, match=message):
            replace(an_experiment(), **changes)

    def test_when_two_variants_share_a_run_expect_validation_error(self) -> None:
        shared = replace(a_variant("fast"), run_id=a_variant("base").run_id)

        with pytest.raises(ValidationError, match="its own run"):
            an_experiment(a_variant("base"), shared)

    @pytest.mark.parametrize("name", ["-starts-with-dash", "has space", "x" * 101])
    def test_when_variant_name_is_invalid_expect_validation_error(self, name) -> None:
        with pytest.raises(ValidationError, match="variant names"):
            a_variant(name)
