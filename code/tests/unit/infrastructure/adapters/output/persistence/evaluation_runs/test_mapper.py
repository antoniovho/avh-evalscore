from dataclasses import replace

import pytest

from evalscore.domain.model.evaluation_runs.evaluation_result import TrajectoryCheck
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.mappers.evaluation_run_persistence_mapper import (  # noqa: E501
    result_from_record,
    result_to_record,
    run_from_record,
    run_to_record,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.mappers.evaluation_persistence_mapper import (  # noqa: E501
    evaluation_to_payload,
)
from tests.mothers.evaluations import a_result, a_run, a_trajectory_case, an_errored_result


class TestEvaluationRunPersistenceMapper:
    @pytest.mark.parametrize("legacy_snapshot", [False, True], ids=["full", "legacy"])
    def test_when_run_snapshot_is_restored_expect_compatible_domain_state(
        self, legacy_snapshot: bool
    ) -> None:
        run = a_run()
        record = run_to_record(run)
        if legacy_snapshot:
            record.snapshot = evaluation_to_payload(run.snapshot)
        expected = replace(run, case_snapshot=()) if legacy_snapshot else run

        restored = run_from_record(record)

        assert restored == expected

    def test_when_result_is_restored_expect_target_judge_and_trajectory_evidence(self) -> None:
        check = TrajectoryCheck(
            trace_available=True,
            passed=False,
            missing_expected_steps=a_trajectory_case().expected_steps,
        )
        result = a_result().with_trajectory_check(check)
        record = result_to_record(result)

        restored = result_from_record(record)

        assert restored == result

    def test_when_errored_result_is_stored_expect_status_and_error_round_trip(self) -> None:
        result = an_errored_result()

        record = result_to_record(result)

        assert (record.status, record.score, record.passed, record.reasoning) == (
            "ERROR",
            None,
            None,
            None,
        )
        assert record.error_code == "EVALUATION_ENGINE_ERROR"
        assert record.error_message == "TimeoutError: judge did not answer"
        assert result_from_record(record) == result

    def test_when_truncated_result_is_stored_expect_flags_round_trip(self) -> None:
        result = a_result().bounded(20)

        record = result_to_record(result)

        assert record.output_truncated is True
        assert record.trace is not None and record.trace["steps"][0]["truncated"] is True
        assert result_from_record(record) == result
