from dataclasses import replace
from uuid import UUID

import pytest

from evalscore.application.commands.comparisons import (
    SetEvaluationBaselineCommand,
    SetGatePolicyCommand,
)
from evalscore.application.queries.comparisons import CompareEvaluationRunQuery
from evalscore.application.use_cases.comparisons.compare_evaluation_run_use_case import (
    CompareEvaluationRunUseCase,
)
from evalscore.application.use_cases.comparisons.delete_evaluation_baseline_use_case import (
    DeleteEvaluationBaselineUseCase,
)
from evalscore.application.use_cases.comparisons.delete_gate_policy_use_case import (
    DeleteGatePolicyUseCase,
)
from evalscore.application.use_cases.comparisons.get_evaluation_baseline_use_case import (
    GetEvaluationBaselineUseCase,
)
from evalscore.application.use_cases.comparisons.get_evaluation_run_gate_use_case import (
    GetEvaluationRunGateUseCase,
)
from evalscore.application.use_cases.comparisons.get_gate_policy_use_case import (
    GetGatePolicyUseCase,
)
from evalscore.application.use_cases.comparisons.set_evaluation_baseline_use_case import (
    SetEvaluationBaselineUseCase,
)
from evalscore.application.use_cases.comparisons.set_gate_policy_use_case import (
    SetGatePolicyUseCase,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.evaluation_run_not_completed_error import (
    EvaluationRunNotCompletedError,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError
from tests.mothers.application import (
    FIXED_TIME,
    FixedClock,
    InMemoryEvaluationRepository,
    InMemoryEvaluationRunRepository,
)
from tests.mothers.comparisons import InMemoryComparisonSettings, a_baseline, a_gate_policy
from tests.mothers.evaluations import EVALUATION_ID, a_run, an_evaluation
from tests.mothers.experiments import RUN_IDS, a_scored_result


class _Fixture:
    def __init__(self) -> None:
        self.evaluations = InMemoryEvaluationRepository()
        self.evaluations.evaluations[EVALUATION_ID] = an_evaluation()
        self.runs = InMemoryEvaluationRunRepository(
            [
                replace(a_run(), identifier=identifier, status=EvaluationRunStatus.COMPLETED)
                for identifier in RUN_IDS.values()
            ]
        )
        self.baselines = InMemoryComparisonSettings()
        self.policies = InMemoryComparisonSettings()
        self.runs.results = [
            a_scored_result(0.9, run_id=RUN_IDS["base"]),
            a_scored_result(0.6, run_id=RUN_IDS["fast"]),
            a_scored_result(0.5, run_id=RUN_IDS["smart"]),
        ]
        self.set_baseline = SetEvaluationBaselineUseCase(
            self.evaluations, self.runs, self.baselines, FixedClock()
        )
        self.set_policy = SetGatePolicyUseCase(self.evaluations, self.policies, FixedClock())
        self.compare = CompareEvaluationRunUseCase(self.runs, self.baselines, self.policies)
        self.gate = GetEvaluationRunGateUseCase(self.runs, self.baselines, self.policies)


class TestBaseline:
    async def test_when_baseline_is_set_replaced_read_and_deleted_expect_current_value(self):
        f = _Fixture()
        for run_id in (RUN_IDS["base"], RUN_IDS["smart"]):
            baseline = await f.set_baseline.execute(
                SetEvaluationBaselineCommand(EVALUATION_ID, run_id)
            )
            assert baseline.run_id == run_id
            assert baseline.updated_at == FIXED_TIME
            assert (
                await GetEvaluationBaselineUseCase(f.evaluations, f.baselines).execute(
                    EVALUATION_ID
                )
                == baseline
            )
        delete = DeleteEvaluationBaselineUseCase(f.evaluations, f.baselines)
        await delete.execute(EVALUATION_ID)
        with pytest.raises(EntityNotFoundError):
            await delete.execute(EVALUATION_ID)

    @pytest.mark.parametrize("status", [s for s in EvaluationRunStatus if s.value != "COMPLETED"])
    async def test_when_run_is_not_completed_expect_conflict_without_write(self, status):
        f = _Fixture()
        f.runs.runs[RUN_IDS["base"]].status = status
        with pytest.raises(EvaluationRunNotCompletedError):
            await f.set_baseline.execute(
                SetEvaluationBaselineCommand(EVALUATION_ID, RUN_IDS["base"])
            )
        assert not f.baselines.values

    async def test_when_run_belongs_elsewhere_expect_validation_without_write(self):
        f = _Fixture()
        f.runs.runs[RUN_IDS["base"]].evaluation_id = UUID(int=99)
        with pytest.raises(ValidationError, match="another evaluation"):
            await f.set_baseline.execute(
                SetEvaluationBaselineCommand(EVALUATION_ID, RUN_IDS["base"])
            )
        assert not f.baselines.values


class TestGatePolicy:
    async def test_when_policy_is_replaced_expect_omitted_rules_cleared(self):
        f = _Fixture()
        await f.set_policy.execute(SetGatePolicyCommand(EVALUATION_ID, min_pass_rate=1))
        policy = await f.set_policy.execute(
            SetGatePolicyCommand(EVALUATION_ID, required_metrics=("accuracy",))
        )
        assert policy.min_pass_rate is None
        assert policy.updated_at == FIXED_TIME
        assert (
            await GetGatePolicyUseCase(f.evaluations, f.policies).execute(EVALUATION_ID) == policy
        )
        delete = DeleteGatePolicyUseCase(f.evaluations, f.policies)
        await delete.execute(EVALUATION_ID)
        with pytest.raises(EntityNotFoundError):
            await delete.execute(EVALUATION_ID)

    async def test_when_metric_is_not_in_scorecard_expect_validation_without_write(self):
        f = _Fixture()
        with pytest.raises(ValidationError, match="not in the evaluation scorecard"):
            await f.set_policy.execute(
                SetGatePolicyCommand(EVALUATION_ID, required_metrics=("unknown",))
            )
        assert not f.policies.values


class TestComparison:
    @pytest.mark.parametrize("explicit", [False, True])
    async def test_when_baseline_is_selected_expect_comparison_and_matching_gate(self, explicit):
        f = _Fixture()
        await f.baselines.save(a_baseline())
        await f.policies.save(a_gate_policy(max_score_drop=0.1))
        chosen = RUN_IDS["smart"] if explicit else RUN_IDS["base"]
        comparison = await f.compare.execute(
            CompareEvaluationRunQuery(RUN_IDS["fast"], chosen if explicit else None)
        )
        assert comparison.baseline_run_id == chosen
        assert comparison.gate.baseline_run_id == chosen
        assert comparison.gate.verdict == ("PASS" if explicit else "FAIL")
        stored = await f.gate.execute(RUN_IDS["fast"])
        assert stored.baseline_run_id == RUN_IDS["base"]
        assert stored.verdict == "FAIL"

    async def test_when_policy_is_absent_expect_comparison_without_gate(self):
        f = _Fixture()
        comparison = await f.compare.execute(
            CompareEvaluationRunQuery(RUN_IDS["fast"], RUN_IDS["base"])
        )
        assert comparison.gate is None
        with pytest.raises(EntityNotFoundError):
            await f.gate.execute(RUN_IDS["fast"])

    async def test_when_baseline_is_absent_expect_invalid_comparison_but_relative_gate_skipped(
        self,
    ):
        f = _Fixture()
        with pytest.raises(ValidationError, match="no baseline"):
            await f.compare.execute(CompareEvaluationRunQuery(RUN_IDS["fast"]))
        await f.policies.save(a_gate_policy(min_pass_rate=None, max_score_drop=0))
        verdict = await f.gate.execute(RUN_IDS["fast"])
        assert verdict.verdict == "PASS"
        assert verdict.checks[0].status == "SKIPPED"

    @pytest.mark.parametrize("side", ["base", "fast"])
    async def test_when_either_run_is_unfinished_expect_comparison_conflict(self, side):
        f = _Fixture()
        f.runs.runs[RUN_IDS[side]].status = EvaluationRunStatus.RUNNING
        with pytest.raises(EvaluationRunNotCompletedError):
            await f.compare.execute(CompareEvaluationRunQuery(RUN_IDS["fast"], RUN_IDS["base"]))

    async def test_when_baseline_belongs_elsewhere_expect_comparison_validation(self):
        f = _Fixture()
        f.runs.runs[RUN_IDS["base"]].evaluation_id = UUID(int=99)
        with pytest.raises(ValidationError, match="another evaluation"):
            await f.compare.execute(CompareEvaluationRunQuery(RUN_IDS["fast"], RUN_IDS["base"]))

    async def test_when_run_is_unfinished_expect_gate_conflict(self):
        f = _Fixture()
        await f.policies.save(a_gate_policy())
        f.runs.runs[RUN_IDS["fast"]].status = EvaluationRunStatus.RUNNING
        with pytest.raises(EvaluationRunNotCompletedError):
            await f.gate.execute(RUN_IDS["fast"])


@pytest.mark.parametrize("missing_evaluation", [False, True])
@pytest.mark.parametrize("kind", ["baseline", "policy"])
async def test_when_evaluation_or_settings_are_missing_expect_not_found(missing_evaluation, kind):
    f = _Fixture()
    if missing_evaluation:
        f.evaluations.evaluations.clear()
        await f.baselines.save(a_baseline())
        await f.policies.save(a_gate_policy())
    use_case = (
        GetEvaluationBaselineUseCase(f.evaluations, f.baselines)
        if kind == "baseline"
        else GetGatePolicyUseCase(f.evaluations, f.policies)
    )
    with pytest.raises(EntityNotFoundError):
        await use_case.execute(EVALUATION_ID)


async def test_when_run_is_missing_expect_not_found():
    f = _Fixture()
    with pytest.raises(EntityNotFoundError):
        await f.compare.execute(CompareEvaluationRunQuery(UUID(int=999)))
    with pytest.raises(EntityNotFoundError):
        await f.set_baseline.execute(SetEvaluationBaselineCommand(EVALUATION_ID, UUID(int=999)))
