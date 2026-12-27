from dataclasses import replace

from evalscore.domain.model.comparisons.gate import (
    GateCheck,
    GateCheckStatus,
    GateRule,
    GateVerdict,
    GateVerdictValue,
)
from evalscore.domain.model.comparisons.run_comparison import compare_runs
from evalscore.infrastructure.adapters.input.rest.comparisons.comparison_mapper import (
    ComparisonRestMapper,
)
from tests.mothers.evaluations import EVALUATION_ID, NOW, RUN_ID
from tests.mothers.experiments import RUN_IDS, a_scored_result


def test_comparison_mapper_maps_commands_and_settings() -> None:
    request = type("Request", (), {"run_id": RUN_ID})()
    command = ComparisonRestMapper.to_set_baseline_command(EVALUATION_ID, request)
    assert (command.evaluation_id, command.run_id) == (EVALUATION_ID, RUN_ID)
    query = ComparisonRestMapper.to_compare_query(RUN_ID, None)
    assert query.run_id == RUN_ID and query.baseline_run_id is None


def test_comparison_mapper_maps_full_comparison_and_gate() -> None:
    comparison = compare_runs(
        RUN_IDS["fast"],
        [a_scored_result(0.9, run_id=RUN_IDS["fast"])],
        RUN_IDS["base"],
        [a_scored_result(0.5, run_id=RUN_IDS["base"])],
    )
    verdict = GateVerdict(
        RUN_IDS["fast"],
        RUN_IDS["base"],
        GateVerdictValue.PASS,
        (GateCheck(GateRule.MIN_PASS_RATE, GateCheckStatus.PASSED, actual=1, limit=0.8),),
    )
    response = ComparisonRestMapper.to_run_comparison(replace(comparison, gate=verdict))
    assert response.summary.candidate.run_id == RUN_IDS["fast"]
    assert response.gate.verdict == "PASS"
    assert response.cases[0].change == "IMPROVEMENT"


def test_comparison_mapper_maps_baseline_policy_and_verdict() -> None:
    baseline = type(
        "Baseline",
        (),
        {"evaluation_id": EVALUATION_ID, "run_id": RUN_ID, "updated_at": NOW},
    )()
    assert ComparisonRestMapper.to_baseline(baseline).run_id == RUN_ID
    verdict = GateVerdict(RUN_ID, None, GateVerdictValue.FAIL, ())
    assert ComparisonRestMapper.to_gate_verdict(verdict).verdict == "FAIL"
