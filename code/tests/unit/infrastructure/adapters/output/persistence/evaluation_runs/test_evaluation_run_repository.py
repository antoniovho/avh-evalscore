from dataclasses import replace
from datetime import timedelta

import pytest
from pytest_mock import MockerFixture
from sqlalchemy.dialects import postgresql

from evalscore.application.queries.evaluation_runs import ListEvaluationRunsQuery
from evalscore.config import TraceSettings
from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRunStatus,
    EvaluationRunSummary,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.dtos.evaluation_run_dto import (  # noqa: E501
    EvaluationResultRecord,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.evaluation_run_persistence_adapter import (  # noqa: E501
    EvaluationRunPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.mappers.evaluation_run_persistence_mapper import (  # noqa: E501
    run_to_record,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.repositories import (
    evaluation_run_repository,
)
from tests.mothers.evaluations import (
    NOW,
    a_result,
    a_run,
)


def _repository(database) -> EvaluationRunPersistenceAdapter:
    return EvaluationRunPersistenceAdapter(
        evaluation_run_repository.EvaluationRunRepository(database), TraceSettings()
    )


class TestPostgresEvaluationRunRepository:
    @pytest.mark.parametrize("existing", [False, True], ids=["insert", "update"])
    async def test_when_run_is_saved_expect_lifecycle_and_immutable_snapshot(
        self, database, session, existing: bool
    ) -> None:
        run = a_run()
        run.start(NOW + timedelta(seconds=1))
        record = run_to_record(run)
        snapshot = record.snapshot
        session.get.return_value = record if existing else None

        saved = await _repository(database).save(run)

        record = record if existing else session.add.call_args.args[0]
        assert saved == run
        assert record.status == "RUNNING"
        assert record.started_at == run.started_at
        assert record.updated_at == run.started_at
        if existing:
            assert record.snapshot == snapshot
        else:
            assert record.snapshot["evaluation"]["name"] == run.snapshot.name
            assert len(record.snapshot["cases"]) == 1
        session.commit.assert_awaited_once()

    async def test_when_no_pending_run_exists_expect_none_without_flush(
        self, database, session
    ) -> None:
        session.scalar.return_value = None

        claimed = await _repository(database).claim_next_created(NOW)

        assert claimed is None
        session.flush.assert_not_awaited()

    async def test_when_pending_run_exists_expect_running_record_and_atomic_skip_locked_claim(
        self, database, session
    ) -> None:
        repository = _repository(database)
        await repository.save(a_run())
        record = session.add.call_args.args[0]
        session.scalar.return_value = record

        claimed = await repository.claim_next_created(NOW)

        assert claimed is not None
        assert claimed.status is EvaluationRunStatus.RUNNING
        assert claimed.started_at == NOW
        assert claimed.case_snapshot == a_run().case_snapshot
        statement = session.scalar.call_args.args[0]
        assert "FOR UPDATE SKIP LOCKED" in str(statement.compile(dialect=postgresql.dialect()))
        session.flush.assert_awaited_once()

    async def test_when_new_result_is_saved_expect_trace_and_metric_scores_persisted(
        self, database, session
    ) -> None:
        result = a_result()

        saved = await _repository(database).save_result(result)

        record = session.add.call_args.args[0]
        assert isinstance(record, EvaluationResultRecord)
        assert saved == result
        assert record.trace["steps"][0]["name"] == "get_order"
        assert record.metric_scores[0]["id"] == "accuracy"
        assert record.metric_scores[0]["judge_trace"]["steps"][0]["metadata"] == {"role": "judge"}
        session.commit.assert_awaited_once()

    async def test_when_result_is_saved_again_expect_original_immutable_result(
        self, database, session
    ) -> None:
        repository = _repository(database)
        result = a_result()
        await repository.save_result(result)
        session.get.return_value = session.add.call_args.args[0]
        session.commit.reset_mock()
        session.add.reset_mock()

        saved = await repository.save_result(replace(result, score=0.0, passed=False))

        assert saved == result
        session.add.assert_not_called()
        session.commit.assert_not_awaited()

    @pytest.mark.parametrize("exists", [False, True], ids=["missing", "persisted"])
    async def test_when_run_is_queried_expect_optional_domain_run(
        self, database, session, exists: bool
    ) -> None:
        repository = _repository(database)
        run = a_run()
        if exists:
            await repository.save(run)
            session.get.return_value = session.add.call_args.args[0]

        found = await repository.find_by_id(run.identifier)

        assert found == (run if exists else None)

    async def test_when_listing_runs_expect_evaluation_scope_and_domain_snapshots(
        self, database, session, mocker: MockerFixture
    ) -> None:
        repository = _repository(database)
        run = a_run()
        await repository.save(run)
        session.scalars.return_value = mocker.Mock()
        session.scalars.return_value.all.return_value = [session.add.call_args.args[0]]
        session.execute.return_value.scalar_one.return_value = 4
        session.execute.return_value.all.return_value = [
            (run.identifier, "PASSED", 2),
            (run.identifier, "ERROR", 1),
        ]

        page = await repository.find_page(
            ListEvaluationRunsQuery(evaluation_id=run.evaluation_id, offset=1, limit=1)
        )

        assert page.data == (replace(run, summary=EvaluationRunSummary(passed=2, errored=1)),)
        assert page.total == 4
        assert session.scalars.call_args.args[0].compile().params == {
            "evaluation_id_1": run.evaluation_id,
            "param_1": 1,
            "param_2": 1,
        }

    async def test_when_listing_results_expect_run_scope_and_persisted_evidence(
        self, database, session, mocker: MockerFixture
    ) -> None:
        repository = _repository(database)
        result = a_result()
        await repository.save_result(result)
        session.scalars.return_value = mocker.Mock()
        session.scalars.return_value.all.return_value = [session.add.call_args.args[0]]

        results = await repository.list_results(result.run_id)

        assert results == [result]
        assert session.scalars.call_args.args[0].compile().params == {"run_id_1": result.run_id}

    async def test_when_result_exceeds_storage_limit_expect_bounded_flagged_record(
        self, database, session
    ) -> None:
        repository = EvaluationRunPersistenceAdapter(
            evaluation_run_repository.EvaluationRunRepository(database),
            TraceSettings(max_field_chars=10_000),
        )
        result = replace(a_result(), output="o" * 20_000)

        saved = await repository.save_result(result)

        record = session.add.call_args.args[0]
        assert len(record.output) == 10_000
        assert record.output_truncated is True
        assert record.trace["steps"][0]["truncated"] is False
        assert saved.output_truncated is True

    @pytest.mark.parametrize("exists", [False, True], ids=["missing", "persisted"])
    async def test_when_result_is_queried_expect_run_scoped_domain_result(
        self, database, session, exists: bool
    ) -> None:
        repository = _repository(database)
        result = a_result()
        await repository.save_result(result)
        session.scalar.return_value = session.add.call_args.args[0] if exists else None

        found = await repository.find_result(result.run_id, result.identifier)

        assert found == (result if exists else None)
        assert session.scalar.call_args.args[0].compile().params == {
            "id_1": result.identifier,
            "run_id_1": result.run_id,
        }
