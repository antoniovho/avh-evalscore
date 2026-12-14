from evalscore.infrastructure.adapters.output.health.postgres_health_adapter import (
    PostgresHealthAdapter,
)


class TestPostgresHealthAdapter:
    async def test_when_query_succeeds_expect_up(self, database, session) -> None:
        up = await PostgresHealthAdapter(database).is_up()

        assert up is True
        assert str(session.execute.call_args.args[0]) == "SELECT 1"

    async def test_when_query_fails_expect_down_without_raising(self, database, session) -> None:
        session.execute.side_effect = OSError("connection refused")

        up = await PostgresHealthAdapter(database).is_up()

        assert up is False
