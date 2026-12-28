import os

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Connection, inspect, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.base import (
    DATABASE_SCHEMA,
    Base,
)
from tests.integration.conftest import run_alembic

pytestmark = pytest.mark.integration

TABLES = {
    "imported_traces",
    "prompt_optimizations",
    "result_annotations",
    "evaluations",
    "evaluation_cases",
    "evaluation_runs",
    "evaluation_results",
    "prompts",
    "prompt_versions",
    "experiments",
    "experiment_variants",
    "evaluation_baselines",
    "evaluation_gate_policies",
}


@pytest.fixture
async def connection():
    if os.environ.get("EVALSCORE_RUN_DB_INTEGRATION") != "1":
        pytest.skip("set EVALSCORE_RUN_DB_INTEGRATION=1 to run database integration tests")
    database_url = os.environ.get("EVALSCORE_INTEGRATION_DATABASE_URL")
    if database_url is None or not database_url.endswith("_test"):
        pytest.fail("EVALSCORE_INTEGRATION_DATABASE_URL must point to a '_test' database")
    engine = create_async_engine(database_url)
    try:
        async with engine.connect() as connection:
            await connection.execute(text(f"DROP SCHEMA IF EXISTS {DATABASE_SCHEMA} CASCADE"))
            await connection.commit()
            yield connection
            await connection.execute(text(f"DROP SCHEMA IF EXISTS {DATABASE_SCHEMA} CASCADE"))
            await connection.commit()
    finally:
        await engine.dispose()


def _schema_differences(connection: Connection) -> list[object]:
    context = MigrationContext.configure(
        connection,
        opts={
            "include_schemas": True,
            "include_name": lambda name, type_, _parent: (
                type_ != "schema" or name == DATABASE_SCHEMA
            ),
            "include_object": lambda _obj, name, type_, _reflected, _compare: (
                type_ != "table" or name != "alembic_version"
            ),
            "compare_type": True,
            "compare_server_default": False,
        },
    )
    return compare_metadata(context, Base.metadata)


def _tables(connection: Connection) -> set[str]:
    return set(inspect(connection).get_table_names(schema=DATABASE_SCHEMA))


async def test_when_migrated_to_head_expect_schema_matching_orm_metadata(connection) -> None:
    await connection.run_sync(run_alembic, "upgrade", "head")
    await connection.commit()

    differences = await connection.run_sync(_schema_differences)

    assert differences == []
    assert await connection.run_sync(_tables) == TABLES | {"alembic_version"}


async def test_when_downgraded_to_base_expect_application_tables_removed(connection) -> None:
    await connection.run_sync(run_alembic, "upgrade", "head")
    await connection.commit()

    await connection.run_sync(run_alembic, "downgrade", "base")
    await connection.commit()

    assert await connection.run_sync(_tables) == {"alembic_version"}


_EVALUATION_ID = "00000000-0000-0000-0000-000000000001"
_CASE_ID = "00000000-0000-0000-0000-000000000002"
_RUN_ID = "00000000-0000-0000-0000-000000000003"
_RESULT_ID = "00000000-0000-0000-0000-000000000004"
_EVALUATOR = (
    '{"profile": "judge", "model": "openai/gpt-4.1-mini", "metric": "G_EVAL",'
    ' "criteria": "Be accurate.", "threshold": 0.8}'
)
_JUDGE_TRACE = '{"steps": [{"kind": "MODEL", "name": "judge"}]}'


async def _insert_phase_one_rows(connection) -> None:
    await connection.execute(
        text(
            f"""
            INSERT INTO {DATABASE_SCHEMA}.evaluations
                (id, name, target, evaluator, repetitions, concurrency)
            VALUES (:id, 'Legacy', '{{"kind": "HTTP", "profile": "runtime"}}',
                CAST(:evaluator AS jsonb), 1, 1)
            """
        ),
        {"id": _EVALUATION_ID, "evaluator": _EVALUATOR},
    )
    await connection.execute(
        text(
            f"""
            INSERT INTO {DATABASE_SCHEMA}.evaluation_cases (id, evaluation_id, kind, input)
            VALUES (:id, :evaluation_id, 'SINGLE_TURN', 'Where is my order?')
            """
        ),
        {"id": _CASE_ID, "evaluation_id": _EVALUATION_ID},
    )
    await connection.execute(
        text(
            f"""
            INSERT INTO {DATABASE_SCHEMA}.evaluation_runs (id, evaluation_id, snapshot, status)
            VALUES (:id, :evaluation_id,
                jsonb_build_object('evaluation', jsonb_build_object(
                    'name', 'Legacy', 'evaluator', CAST(:evaluator AS jsonb)
                ), 'cases', '[]'::jsonb),
                'COMPLETED')
            """
        ),
        {"id": _RUN_ID, "evaluation_id": _EVALUATION_ID, "evaluator": _EVALUATOR},
    )
    await connection.execute(
        text(
            f"""
            INSERT INTO {DATABASE_SCHEMA}.evaluation_results
                (id, run_id, case_id, attempt, status, score, passed, reasoning, judge_trace)
            VALUES (:id, :run_id, :case_id, 1, 'PASSED', 0.9, true, 'Accurate.',
                CAST(:trace AS jsonb))
            """
        ),
        {"id": _RESULT_ID, "run_id": _RUN_ID, "case_id": _CASE_ID, "trace": _JUDGE_TRACE},
    )


async def test_when_phase_one_data_is_migrated_expect_single_metric_scorecard(
    connection,
) -> None:
    await connection.run_sync(run_alembic, "upgrade", "0001")
    await _insert_phase_one_rows(connection)
    await connection.commit()

    await connection.run_sync(run_alembic, "upgrade", "0002")
    await connection.commit()

    scorecard = (
        await connection.execute(text(f"SELECT scorecard FROM {DATABASE_SCHEMA}.evaluations"))
    ).scalar_one()
    expected_scorecard = {
        "judge": {"profile": "judge", "model": "openai/gpt-4.1-mini"},
        "metrics": [
            {
                "id": "g-eval",
                "kind": "G_EVAL",
                "threshold": 0.8,
                "weight": 1,
                "params": {"criteria": "Be accurate."},
            }
        ],
    }
    assert scorecard == expected_scorecard
    snapshot = (
        await connection.execute(text(f"SELECT snapshot FROM {DATABASE_SCHEMA}.evaluation_runs"))
    ).scalar_one()
    assert snapshot["evaluation"] == {"name": "Legacy", "scorecard": expected_scorecard}
    metric_scores = (
        await connection.execute(
            text(f"SELECT metric_scores FROM {DATABASE_SCHEMA}.evaluation_results")
        )
    ).scalar_one()
    assert metric_scores == [
        {
            "id": "g-eval",
            "kind": "G_EVAL",
            "score": 0.9,
            "passed": True,
            "reasoning": "Accurate.",
            "judge_trace": {"steps": [{"kind": "MODEL", "name": "judge"}]},
            "error_code": None,
            "error_message": None,
        }
    ]

    await connection.run_sync(run_alembic, "downgrade", "0001")
    await connection.commit()

    evaluator = (
        await connection.execute(text(f"SELECT evaluator FROM {DATABASE_SCHEMA}.evaluations"))
    ).scalar_one()
    assert evaluator["metric"] == "G_EVAL"
    assert evaluator["criteria"] == "Be accurate."
    judge_trace = (
        await connection.execute(
            text(f"SELECT judge_trace FROM {DATABASE_SCHEMA}.evaluation_results")
        )
    ).scalar_one()
    assert judge_trace == {"steps": [{"kind": "MODEL", "name": "judge"}]}


async def test_when_scorecard_has_no_judge_expect_downgrade_rejected(connection) -> None:
    await connection.run_sync(run_alembic, "upgrade", "0001")
    await _insert_phase_one_rows(connection)
    await connection.commit()
    await connection.run_sync(run_alembic, "upgrade", "0002")
    await connection.execute(
        text(f"UPDATE {DATABASE_SCHEMA}.evaluations SET scorecard = scorecard - 'judge'")
    )
    await connection.commit()

    with pytest.raises(DBAPIError, match="cannot be downgraded"):
        await connection.run_sync(run_alembic, "downgrade", "0001")
    await connection.rollback()


async def test_when_case_details_migration_runs_expect_empty_defaults_and_clean_downgrade(
    connection,
) -> None:
    await connection.run_sync(run_alembic, "upgrade", "0001")
    await _insert_phase_one_rows(connection)
    await connection.run_sync(run_alembic, "upgrade", "0002")
    await connection.commit()

    await connection.run_sync(run_alembic, "upgrade", "0003")
    await connection.commit()

    details = (
        await connection.execute(
            text(
                f"SELECT variables, context, retrieval_context, expected_tools, tags "
                f"FROM {DATABASE_SCHEMA}.evaluation_cases"
            )
        )
    ).one()
    assert tuple(details) == ({}, [], [], [], [])

    await connection.run_sync(run_alembic, "downgrade", "0002")
    await connection.commit()

    columns = await connection.run_sync(
        lambda sync: {
            column["name"]
            for column in inspect(sync).get_columns("evaluation_cases", schema=DATABASE_SCHEMA)
        }
    )
    assert not {"variables", "context", "retrieval_context", "expected_tools", "tags"} & columns
