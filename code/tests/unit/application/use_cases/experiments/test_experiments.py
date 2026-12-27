import asyncio
from dataclasses import replace
from unittest.mock import AsyncMock
from uuid import UUID

import pytest

from evalscore.application.commands.experiments import (
    CreateExperimentCommand,
    ExperimentVariantCommand,
)
from evalscore.application.queries.experiments import ListExperimentsQuery
from evalscore.application.use_cases.experiments.create_experiment_use_case import (
    CreateExperimentUseCase,
)
from evalscore.application.use_cases.experiments.get_experiment_leaderboard_use_case import (
    GetExperimentLeaderboardUseCase,
)
from evalscore.application.use_cases.experiments.get_experiment_use_case import (
    GetExperimentUseCase,
)
from evalscore.application.use_cases.experiments.list_experiments_use_case import (
    ListExperimentsUseCase,
)
from evalscore.application.use_cases.experiments.process_next_experiment_arena_use_case import (
    ProcessNextExperimentArenaUseCase,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation import TargetConfiguration, TargetKind
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
    EvaluationCaseDetails,
    EvaluationCaseKind,
    ExpectedTool,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.evaluation_configuration_unavailable_error import (
    EvaluationConfigurationUnavailableError,
)
from evalscore.domain.model.exceptions.experiment_not_finished_error import (
    ExperimentNotFinishedError,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.experiments.experiment import (
    ArenaStatus,
    Experiment,
    ExperimentStatus,
)
from evalscore.domain.model.experiments.leaderboard import ToolConfusion
from tests.mothers.application import (
    FIXED_TIME,
    AvailableEvaluationChecker,
    CountingIdentifiers,
    FixedClock,
    InMemoryEvaluationRepository,
    UnavailableEvaluationChecker,
)
from tests.mothers.evaluations import (
    EVALUATION_ID,
    NOW,
    a_deterministic_metric,
    a_scorecard,
    an_evaluation,
)
from tests.mothers.experiments import (
    CASE_A,
    CASE_B,
    InMemoryExperimentRepository,
    StubArenaJudge,
    a_failed_attempt,
    a_scored_result,
)
from tests.mothers.prompts import a_prompt_resolver

OTHER_EVALUATION_ID = UUID("00000000-0000-0000-0000-0000000000e9")


def _a_case(case_id: UUID, *tools: str) -> EvaluationCase:
    return EvaluationCase(
        identifier=case_id,
        evaluation_id=EVALUATION_ID,
        kind=EvaluationCaseKind.SINGLE_TURN,
        input=f"question {case_id}",
        messages=(),
        expected_output="answer",
        created_at=NOW,
        updated_at=NOW,
        details=EvaluationCaseDetails(
            expected_tools=tuple(ExpectedTool(name=tool) for tool in tools)
        ),
    )


def _a_target(name: str) -> TargetConfiguration:
    return TargetConfiguration(kind=TargetKind.HTTP, profile=f"runtime-{name}")


def _a_command(**changes) -> CreateExperimentCommand:
    command = CreateExperimentCommand(
        name="Model bake-off",
        description=None,
        evaluation_id=EVALUATION_ID,
        variants=(
            ExperimentVariantCommand("base", _a_target("base")),
            ExperimentVariantCommand("fast", _a_target("fast")),
        ),
        baseline_variant="base",
    )
    return replace(command, **changes)


class _Fixture:
    def __init__(self, evaluation=None, availability=None) -> None:
        self.evaluations = InMemoryEvaluationRepository()
        self.evaluations.evaluations[EVALUATION_ID] = evaluation or replace(
            an_evaluation(), repetitions=3
        )
        self.evaluations.cases[EVALUATION_ID] = [
            _a_case(CASE_A, "get_order"),
            _a_case(CASE_B),
        ]
        self.experiments = InMemoryExperimentRepository()
        self.runs = self.experiments.runs
        self.create = CreateExperimentUseCase(
            self.evaluations,
            self.experiments,
            availability or AvailableEvaluationChecker(),
            a_prompt_resolver(),
            FixedClock(),
            CountingIdentifiers(),
        )

    def finish(self, experiment: Experiment, status=EvaluationRunStatus.COMPLETED, **by_variant):
        for variant in experiment.variants:
            self.runs.runs[variant.run_id].status = by_variant.get(variant.name, status)

    def add_results(self, experiment: Experiment, scores: dict[str, tuple[float, float]]) -> None:
        run_ids = {variant.name: variant.run_id for variant in experiment.variants}
        for name, (score_a, score_b) in scores.items():
            self.runs.results += [
                a_scored_result(
                    score_a, case_id=CASE_A, run_id=run_ids[name], tools=("get_order",)
                ),
                a_scored_result(score_b, case_id=CASE_B, run_id=run_ids[name]),
            ]


class TestCreateExperimentUseCase:
    async def test_when_created_expect_one_pinned_run_per_variant_target(self) -> None:
        fixture = _Fixture()

        experiment = await fixture.create.execute(_a_command(repetitions=2))

        runs = [fixture.runs.runs[variant.run_id] for variant in experiment.variants]
        assert [run.snapshot.target.profile for run in runs] == ["runtime-base", "runtime-fast"]
        assert all(run.status is EvaluationRunStatus.CREATED for run in runs)
        assert all(run.snapshot.repetitions == 2 for run in runs)
        assert all(
            [case.identifier for case in run.case_snapshot] == [CASE_A, CASE_B] for run in runs
        )
        assert (experiment.repetitions, experiment.created_at) == (2, FIXED_TIME)
        assert experiment.arena_status is ArenaStatus.NOT_REQUESTED
        assert experiment.status is ExperimentStatus.RUNNING
        assert fixture.experiments.experiments[experiment.identifier].name == "Model bake-off"

    @pytest.mark.parametrize(("evaluation_repetitions", "expected"), [(3, 3), (25, 10)])
    async def test_when_repetitions_are_omitted_expect_evaluation_repetitions_capped(
        self, evaluation_repetitions, expected
    ) -> None:
        fixture = _Fixture(replace(an_evaluation(), repetitions=evaluation_repetitions))

        experiment = await fixture.create.execute(_a_command())

        assert experiment.repetitions == expected

    async def test_when_arena_is_requested_expect_it_pending(self) -> None:
        fixture = _Fixture()

        experiment = await fixture.create.execute(_a_command(arena_criteria="Prefer concise"))

        assert (experiment.arena_status, experiment.arena_criteria) == (
            ArenaStatus.PENDING,
            "Prefer concise",
        )

    async def test_when_arena_has_no_judge_expect_validation_error(self) -> None:
        fixture = _Fixture(
            replace(an_evaluation(), scorecard=a_scorecard(a_deterministic_metric()))
        )

        with pytest.raises(ValidationError, match="requires the evaluation scorecard"):
            await fixture.create.execute(_a_command(arena_criteria="Prefer concise"))

    async def test_when_evaluation_is_missing_expect_not_found(self) -> None:
        fixture = _Fixture()

        with pytest.raises(EntityNotFoundError):
            await fixture.create.execute(_a_command(evaluation_id=OTHER_EVALUATION_ID))

    async def test_when_a_model_is_unavailable_expect_nothing_persisted(self) -> None:
        fixture = _Fixture(availability=UnavailableEvaluationChecker())

        with pytest.raises(EvaluationConfigurationUnavailableError):
            await fixture.create.execute(_a_command())

        assert (fixture.runs.runs, fixture.experiments.experiments) == ({}, {})

    async def test_when_baseline_is_unknown_expect_nothing_persisted(self) -> None:
        fixture = _Fixture()

        with pytest.raises(ValidationError, match="baseline variant"):
            await fixture.create.execute(_a_command(baseline_variant="smart"))

        assert (fixture.runs.runs, fixture.experiments.experiments) == ({}, {})


class TestGetAndListExperiments:
    async def test_when_runs_progress_expect_live_variant_statuses(self) -> None:
        fixture = _Fixture()
        created = await fixture.create.execute(_a_command())
        fixture.finish(created, fast=EvaluationRunStatus.FAILED)

        experiment = await GetExperimentUseCase(fixture.experiments).execute(created.identifier)

        assert [variant.run_status for variant in experiment.variants] == [
            EvaluationRunStatus.COMPLETED,
            EvaluationRunStatus.FAILED,
        ]
        assert experiment.status is ExperimentStatus.FAILED

    async def test_when_experiment_is_missing_expect_not_found(self) -> None:
        with pytest.raises(EntityNotFoundError):
            await GetExperimentUseCase(InMemoryExperimentRepository()).execute(OTHER_EVALUATION_ID)

    async def test_when_filtered_by_evaluation_expect_only_its_experiments(self) -> None:
        fixture = _Fixture()
        created = await fixture.create.execute(_a_command())

        page = await ListExperimentsUseCase(fixture.experiments).execute(
            ListExperimentsQuery(offset=0, limit=10, evaluation_id=EVALUATION_ID)
        )
        empty = await ListExperimentsUseCase(fixture.experiments).execute(
            ListExperimentsQuery(offset=0, limit=10, evaluation_id=OTHER_EVALUATION_ID)
        )

        assert ([experiment.identifier for experiment in page.data], page.total) == (
            [created.identifier],
            1,
        )
        assert empty.total == 0


class TestGetExperimentLeaderboardUseCase:
    async def test_when_experiment_is_running_expect_not_finished_error(self) -> None:
        fixture = _Fixture()
        created = await fixture.create.execute(_a_command())

        with pytest.raises(ExperimentNotFinishedError):
            await GetExperimentLeaderboardUseCase(fixture.experiments, fixture.runs).execute(
                created.identifier
            )

    async def test_when_runs_completed_expect_ranked_entries_with_tool_confusion(self) -> None:
        fixture = _Fixture()
        created = await fixture.create.execute(_a_command(repetitions=1))
        fixture.finish(created)
        fixture.add_results(created, {"base": (0.4, 0.3), "fast": (0.9, 0.8)})

        leaderboard = await GetExperimentLeaderboardUseCase(
            fixture.experiments, fixture.runs
        ).execute(created.identifier)

        assert [entry.variant for entry in leaderboard.entries] == ["fast", "base"]
        assert leaderboard.entries[0].comparison.score_delta == pytest.approx(0.5)
        assert leaderboard.entries[0].tool_confusion == (
            ToolConfusion(expected="get_order", chosen="get_order", count=1),
        )

    async def test_when_a_run_failed_expect_leaderboard_without_its_statistics(self) -> None:
        fixture = _Fixture()
        created = await fixture.create.execute(_a_command())
        fixture.finish(created, fast=EvaluationRunStatus.FAILED)
        fixture.add_results(created, {"base": (0.4, 0.3)})

        leaderboard = await GetExperimentLeaderboardUseCase(
            fixture.experiments, fixture.runs
        ).execute(created.identifier)

        assert [(entry.variant, entry.attempts.total) for entry in leaderboard.entries] == [
            ("base", 2),
            ("fast", 0),
        ]

    async def test_when_experiment_is_missing_expect_not_found(self) -> None:
        fixture = _Fixture()

        with pytest.raises(EntityNotFoundError):
            await GetExperimentLeaderboardUseCase(fixture.experiments, fixture.runs).execute(
                OTHER_EVALUATION_ID
            )


class TestProcessNextExperimentArenaUseCase:
    async def test_when_worker_is_cancelled_expect_persisted_failure_and_cancellation(self):
        fixture = _Fixture()
        created = await fixture.create.execute(_a_command(arena_criteria="Prefer concise"))
        fixture.finish(created)
        use_case = self._use_case(fixture, StubArenaJudge())
        use_case._judge = AsyncMock(side_effect=asyncio.CancelledError())
        with pytest.raises(asyncio.CancelledError):
            await use_case.execute()
        stored = await fixture.experiments.find_by_id(created.identifier)
        assert stored.arena_status is ArenaStatus.FAILED
        assert stored.status is ExperimentStatus.FAILED

    async def test_when_arena_exceeds_deadline_expect_persisted_failure(self, monkeypatch):
        fixture = _Fixture()
        created = await fixture.create.execute(_a_command(arena_criteria="Prefer concise"))
        fixture.finish(created)
        use_case = self._use_case(fixture, StubArenaJudge())

        async def stalled(_):
            await asyncio.Event().wait()

        use_case._judge = stalled
        monkeypatch.setattr(
            "evalscore.application.use_cases.experiments.process_next_experiment_arena_use_case.ARENA_TIMEOUT_SECONDS",
            0.001,
        )
        result = await use_case.execute()
        assert result.arena_status is ArenaStatus.FAILED
        assert "deadline" in result.arena_error

    def _use_case(
        self, fixture: _Fixture, judge: StubArenaJudge
    ) -> ProcessNextExperimentArenaUseCase:
        return ProcessNextExperimentArenaUseCase(
            fixture.experiments, fixture.runs, judge, FixedClock()
        )

    async def test_when_no_arena_is_ready_expect_none(self) -> None:
        fixture = _Fixture()
        await fixture.create.execute(_a_command(arena_criteria="Prefer concise"))

        assert await self._use_case(fixture, StubArenaJudge()).execute() is None

    async def test_when_runs_completed_expect_every_case_judged(self) -> None:
        fixture = _Fixture()
        created = await fixture.create.execute(_a_command(arena_criteria="Prefer concise"))
        fixture.finish(created)
        fixture.add_results(created, {"base": (0.4, 0.35), "fast": (0.9, 0.8)})
        judge = StubArenaJudge()

        experiment = await self._use_case(fixture, judge).execute()

        assert experiment.arena_status is ArenaStatus.COMPLETED
        assert [(match.case_id, match.winner) for match in experiment.arena_matches] == [
            (CASE_A, "fast"),
            (CASE_B, "base"),
        ]
        judged, criteria, case_id, outputs = judge.calls[0]
        assert (judged, criteria, case_id) == (
            an_evaluation().scorecard.judge,
            "Prefer concise",
            CASE_A,
        )
        assert outputs == {"base": "answer 0.4", "fast": "answer 0.9"}
        assert experiment.status is ExperimentStatus.COMPLETED

    async def test_when_a_case_has_a_single_usable_output_expect_it_skipped(self) -> None:
        fixture = _Fixture()
        created = await fixture.create.execute(_a_command(arena_criteria="Prefer concise"))
        fixture.finish(created)
        base, fast = (variant.run_id for variant in created.variants)
        fixture.runs.results += [
            a_scored_result(0.4, case_id=CASE_A, run_id=base),
            a_failed_attempt(case_id=CASE_A, run_id=fast),
            a_scored_result(0.6, case_id=CASE_B, run_id=base),
            a_scored_result(0.7, case_id=CASE_B, run_id=fast),
        ]

        experiment = await self._use_case(fixture, StubArenaJudge()).execute()

        assert [match.case_id for match in experiment.arena_matches] == [CASE_B]

    async def test_when_a_run_did_not_complete_expect_arena_failed(self) -> None:
        fixture = _Fixture()
        created = await fixture.create.execute(_a_command(arena_criteria="Prefer concise"))
        fixture.finish(created, fast=EvaluationRunStatus.CANCELLED)
        judge = StubArenaJudge()

        experiment = await self._use_case(fixture, judge).execute()

        assert experiment.arena_status is ArenaStatus.FAILED
        assert experiment.arena_error == "not every variant run completed"
        assert judge.calls == []

    async def test_when_the_judge_fails_expect_arena_failed_without_details(self) -> None:
        fixture = _Fixture()
        created = await fixture.create.execute(_a_command(arena_criteria="Prefer concise"))
        fixture.finish(created)
        fixture.add_results(created, {"base": (0.4, 0.3), "fast": (0.9, 0.8)})

        experiment = await self._use_case(
            fixture, StubArenaJudge(RuntimeError("api key sk-secret rejected"))
        ).execute()

        assert experiment.arena_status is ArenaStatus.FAILED
        assert experiment.arena_error == "arena judging failed: RuntimeError"
        assert (
            fixture.experiments.experiments[created.identifier].arena_status is ArenaStatus.FAILED
        )
