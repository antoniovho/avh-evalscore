import pytest
from pytest_mock import MockerFixture
from sqlalchemy import select

from evalscore.infrastructure.adapters.output.commons.persistence.pagination import read_page
from evalscore.infrastructure.adapters.output.evaluations.persistence.dtos.evaluation_dto import (  # noqa: E501
    EvaluationRecord,
)


class TestReadPage:
    async def test_when_page_is_read_expect_sql_window_and_unpaged_count(
        self, database, session, mocker: MockerFixture
    ) -> None:
        records = [EvaluationRecord(name="Order support")]
        session.execute.return_value.scalar_one.return_value = 7
        session.scalars.return_value = mocker.Mock()
        session.scalars.return_value.all.return_value = records
        statement = select(EvaluationRecord).order_by(EvaluationRecord.name.desc())

        page, total = await read_page(database, statement, 2, 3)

        assert page == records
        assert total == 7
        assert session.scalars.call_args.args[0].compile().params == {"param_1": 3, "param_2": 2}
        count_statement = str(session.execute.call_args.args[0])
        assert "count(" in count_statement
        assert "FROM avh_evalscore_v1.evaluations" in count_statement
        assert "ORDER BY" not in count_statement
        assert "LIMIT" not in count_statement
        assert "OFFSET" not in count_statement
        session.connection.assert_awaited_once_with(
            execution_options={"isolation_level": "REPEATABLE READ"}
        )

    async def test_when_storage_read_fails_expect_error_propagated_and_transaction_closed(
        self, database, session
    ) -> None:
        session.execute.side_effect = RuntimeError("database unavailable")

        with pytest.raises(RuntimeError, match="database unavailable"):
            await read_page(database, select(EvaluationRecord), 0, 20)

        session.connection.assert_awaited_once_with(
            execution_options={"isolation_level": "REPEATABLE READ"}
        )
        session.begin.return_value.__aexit__.assert_awaited_once()
        session.__aexit__.assert_awaited_once()
        session.scalars.assert_not_awaited()
