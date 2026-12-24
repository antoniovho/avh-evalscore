from dataclasses import replace
from datetime import timedelta

import pytest
from pytest_mock import MockerFixture
from sqlalchemy.dialects import postgresql

from evalscore.application.queries.evaluations import EvaluationSortBy, ListEvaluationsQuery
from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.infrastructure.adapters.output.evaluations.persistence.dtos.evaluation_dto import (
    EvaluationRecord,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.evaluation_persistence_adapter import (  # noqa: E501
    EvaluationPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.mappers.evaluation_persistence_mapper import (  # noqa: E501
    case_to_record,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.repositories.evaluation_repository import (  # noqa: E501
    EvaluationRepository,
)
from tests.mothers.evaluations import (
    NOW,
    a_trajectory_case,
    an_evaluation,
)


def _repository(database) -> EvaluationPersistenceAdapter:
    return EvaluationPersistenceAdapter(EvaluationRepository(database))


class TestPostgresEvaluationRepository:
    async def test_when_new_evaluation_is_saved_expect_insert_and_commit(
        self, database, session
    ) -> None:
        evaluation = an_evaluation()
        repository = _repository(database)

        saved = await repository.save(evaluation)

        record = session.add.call_args.args[0]
        assert isinstance(record, EvaluationRecord)
        assert record.id == evaluation.identifier
        assert record.target == {"kind": "HTTP", "profile": "runtime", "model": None}
        assert record.name == evaluation.name
        assert record.scorecard["metrics"][0]["params"] == {
            "criteria": "The answer must be accurate."
        }
        assert saved == evaluation
        session.commit.assert_awaited_once()

    async def test_when_existing_evaluation_is_saved_expect_update_without_changing_creation(
        self, database, session
    ) -> None:
        evaluation = replace(an_evaluation(), name="Updated", updated_at=NOW + timedelta(days=1))
        record = EvaluationRecord(id=evaluation.identifier, name="Original", created_at=NOW)
        session.get.return_value = record

        await _repository(database).save(evaluation)

        assert record.name == evaluation.name
        assert record.created_at == NOW
        assert record.updated_at == evaluation.updated_at
        session.add.assert_not_called()
        session.commit.assert_awaited_once()

    @pytest.mark.parametrize("existing", [False, True], ids=["insert", "update"])
    async def test_when_case_is_saved_expect_trajectory_and_messages_persisted(
        self, database, session, existing: bool
    ) -> None:
        evaluation_case = a_trajectory_case()
        record = case_to_record(evaluation_case)
        session.get.return_value = record if existing else None

        saved = await _repository(database).save_case(evaluation_case)

        record = record if existing else session.add.call_args.args[0]
        assert saved == evaluation_case
        assert record.kind == "TRAJECTORY"
        assert record.messages == []
        assert record.trajectory["expected_steps"] == [{"kind": "TOOL", "name": "get_order"}]
        assert record.created_at == NOW
        session.commit.assert_awaited_once()

    async def test_when_evaluation_is_missing_expect_none(self, database, session) -> None:
        evaluation = an_evaluation()

        found = await _repository(database).find_by_id(evaluation.identifier)

        assert found is None
        session.get.assert_awaited_once_with(EvaluationRecord, evaluation.identifier)

    async def test_when_case_is_queried_expect_owner_and_case_predicates(
        self, database, session
    ) -> None:
        evaluation_case = a_trajectory_case()
        session.scalar.return_value = None

        found = await _repository(database).find_case_by_id(
            evaluation_case.evaluation_id, evaluation_case.identifier
        )

        statement = session.scalar.call_args.args[0]
        assert statement.compile().params == {
            "id_1": evaluation_case.identifier,
            "evaluation_id_1": evaluation_case.evaluation_id,
        }
        assert found is None

    async def test_when_commit_fails_expect_storage_error_propagated(
        self, database, session
    ) -> None:
        session.commit.side_effect = RuntimeError("database unavailable")
        evaluation = an_evaluation()
        repository = _repository(database)

        with pytest.raises(RuntimeError, match="database unavailable"):
            await repository.save(evaluation)

        session.__aexit__.assert_awaited_once()

    async def test_when_evaluation_exists_expect_domain_round_trip(self, database, session) -> None:
        repository = _repository(database)
        evaluation = an_evaluation()
        await repository.save(evaluation)
        session.get.return_value = session.add.call_args.args[0]

        found = await repository.find_by_id(evaluation.identifier)

        assert found == evaluation

    async def test_when_listing_evaluations_expect_database_page_and_unpaged_total(
        self, database, session, mocker: MockerFixture
    ) -> None:
        repository = _repository(database)
        evaluation = an_evaluation()
        await repository.save(evaluation)
        session.scalars.return_value = mocker.Mock()
        session.scalars.return_value.all.return_value = [session.add.call_args.args[0]]
        session.execute.return_value.scalar_one.return_value = 7

        page = await repository.find_page(ListEvaluationsQuery(offset=2, limit=1))

        assert page.data == (evaluation,)
        assert page.offset == 2
        assert page.limit == 1
        assert page.total == 7
        sql = str(session.scalars.call_args.args[0])
        assert "ORDER BY" in sql
        assert "created_at DESC" in sql
        assert "id DESC" in sql
        assert "LIMIT" in sql
        assert "OFFSET" in sql
        assert "LIMIT" not in str(session.execute.call_args.args[0])

    @pytest.mark.parametrize("order", list(SortOrder))
    async def test_when_name_filter_is_supplied_expect_bound_escaped_ilike_and_name_order(
        self, database, session, mocker: MockerFixture, order: SortOrder
    ) -> None:
        name = "Mi_%/Nombre"
        query = ListEvaluationsQuery(
            offset=0,
            limit=20,
            name=name,
            target_kind=TargetKind.HTTP,
            sort_by=EvaluationSortBy.NAME,
            order=order,
        )
        session.scalars.return_value = mocker.Mock()
        session.scalars.return_value.all.return_value = []
        session.execute.return_value.scalar_one.return_value = 0

        await _repository(database).find_page(query)

        count_statement = session.execute.call_args.args[0].compile(dialect=postgresql.dialect())
        page_statement = session.scalars.call_args.args[0].compile(dialect=postgresql.dialect())
        for statement in (count_statement, page_statement):
            assert " ILIKE " in str(statement)
            assert "ESCAPE '/'" in str(statement)
            assert name not in str(statement)
            assert statement.params["name_1"] == "Mi/_/%//Nombre"
            assert "HTTP" in statement.params.values()
        assert f"ORDER BY avh_evalscore_v1.evaluations.name {order.name}" in str(page_statement)

    async def test_when_cases_exist_expect_owned_case_round_trip(
        self, database, session, mocker: MockerFixture
    ) -> None:
        repository = _repository(database)
        evaluation_case = a_trajectory_case()
        await repository.save_case(evaluation_case)
        record = session.add.call_args.args[0]
        session.scalar.return_value = record
        session.scalars.return_value = mocker.Mock()
        session.scalars.return_value.all.return_value = [record]

        found = await repository.find_case_by_id(
            evaluation_case.evaluation_id, evaluation_case.identifier
        )
        cases = await repository.list_cases(evaluation_case.evaluation_id)

        assert found == evaluation_case
        assert cases == [evaluation_case]
        assert session.scalars.call_args.args[0].compile().params == {
            "evaluation_id_1": evaluation_case.evaluation_id
        }
