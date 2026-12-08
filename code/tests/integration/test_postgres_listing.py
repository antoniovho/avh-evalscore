from dataclasses import replace
from datetime import timedelta
from uuid import UUID

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from evalscore.application.queries.evaluation_runs import (
    EvaluationResultSortBy,
    EvaluationRunSortBy,
    ListEvaluationCaseRunsQuery,
    ListEvaluationRunResultsQuery,
    ListEvaluationRunsQuery,
)
from evalscore.application.queries.evaluations import (
    EvaluationCaseSortBy,
    EvaluationSortBy,
    ListEvaluationCasesQuery,
    ListEvaluationsQuery,
)
from evalscore.application.queries.pagination import SortOrder
from evalscore.config import TraceSettings
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResultStatus
from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRunStatus,
    EvaluationRunSummary,
)
from evalscore.domain.model.evaluations.evaluation import TargetConfiguration, TargetKind
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCaseKind
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_database_configuration import (  # noqa: E501
    PostgresDatabaseConfiguration,
)
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.dtos.evaluation_run_dto import (  # noqa: E501
    EvaluationRunRecord,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.evaluation_run_persistence_adapter import (  # noqa: E501
    EvaluationRunPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.repositories.evaluation_run_repository import (  # noqa: E501
    EvaluationRunRepository,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.evaluation_persistence_adapter import (  # noqa: E501
    EvaluationPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.mappers.evaluation_persistence_mapper import (  # noqa: E501
    evaluation_to_payload,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.repositories.evaluation_repository import (  # noqa: E501
    EvaluationRepository,
)
from tests.mothers.evaluations import (
    CASE_ID,
    EVALUATION_ID,
    NOW,
    RUN_ID,
    a_result,
    a_run,
    a_trajectory_case,
    an_errored_result,
    an_evaluation,
)

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture
async def repositories(integration_database: PostgresDatabaseConfiguration):
    sessions = PostgresSessionProvider(integration_database)
    return (
        EvaluationPersistenceAdapter(EvaluationRepository(sessions)),
        EvaluationRunPersistenceAdapter(EvaluationRunRepository(sessions), TraceSettings()),
    )


@pytest.mark.parametrize("sort_by", list(EvaluationSortBy))
@pytest.mark.parametrize("order", list(SortOrder))
async def test_when_evaluations_are_paged_expect_existing_order_and_filtered_total(
    repositories, sort_by: EvaluationSortBy, order: SortOrder
) -> None:
    evaluations, _ = repositories
    suites = [
        replace(
            an_evaluation(),
            identifier=UUID(int=100 + index),
            name=name,
            created_at=NOW + timedelta(days=index % 3),
            updated_at=NOW + timedelta(days=10 - index),
        )
        for index, name in enumerate(["delta", "alpha", "echo", "bravo", "charlie", "bravo"])
    ]
    for suite in suites:
        await evaluations.save(suite)
    stable = sorted(suites, key=lambda suite: (suite.created_at, suite.identifier), reverse=True)
    expected = sorted(
        stable,
        key={
            EvaluationSortBy.NAME: lambda suite: suite.name,
            EvaluationSortBy.CREATED_AT: lambda suite: suite.created_at,
            EvaluationSortBy.UPDATED_AT: lambda suite: suite.updated_at,
        }[sort_by],
        reverse=order is SortOrder.DESC,
    )

    page = await evaluations.find_page(
        ListEvaluationsQuery(offset=1, limit=2, sort_by=sort_by, order=order)
    )

    assert page.data == tuple(expected[1:3])
    assert (page.offset, page.limit, page.total) == (1, 2, 6)


@pytest.mark.parametrize(
    ("name", "target_kind", "matching"),
    [
        ("strasse_100%/", None, (1,)),
        ("straße", TargetKind.HTTP, (0,)),
        ("_100%/", None, (1, 0)),
        ("ÉVA", None, (3,)),
        ("éva", None, (3,)),
        ("eva", None, ()),
        ("%", None, (1, 0)),
        ("_", None, (1, 0)),
        ("/", None, (2, 1, 0)),
        ("' OR 1=1 --", None, ()),
        ("missing", None, ()),
        ("", TargetKind.LITELLM, (1,)),
    ],
    ids=[
        "case-insensitive-not-casefold",
        "combined-target",
        "combined-literal-wildcards",
        "uppercase-accent",
        "lowercase-accent",
        "accent-preserved",
        "literal-percent",
        "literal-underscore",
        "literal-escape",
        "bound-sql-input",
        "empty",
        "kind",
    ],
)
async def test_when_name_filter_is_applied_expect_ilike_substring_not_sql_wildcards(
    repositories, name: str, target_kind: TargetKind | None, matching: tuple[int, ...]
) -> None:
    evaluations, _ = repositories
    suites = [
        replace(
            an_evaluation(),
            identifier=UUID(int=100 + index),
            name=value,
            target=(
                TargetConfiguration(kind=TargetKind.LITELLM, profile="target", model="model")
                if index == 1
                else an_evaluation().target
            ),
        )
        for index, value in enumerate(
            ["Straße_100%/A", "STRASSE_100%/a", "strasseX100Y/a", "Évaluación"]
        )
    ]
    for suite in suites:
        await evaluations.save(suite)

    page = await evaluations.find_page(
        ListEvaluationsQuery(offset=0, limit=20, name=name, target_kind=target_kind)
    )

    assert page.data == tuple(suites[index] for index in matching)
    assert page.total == len(matching)


@pytest.mark.parametrize("sort_by", list(EvaluationCaseSortBy))
@pytest.mark.parametrize("order", list(SortOrder))
async def test_when_cases_are_paged_expect_owner_kind_and_stable_order(
    repositories, sort_by: EvaluationCaseSortBy, order: SortOrder
) -> None:
    evaluations, _ = repositories
    await evaluations.save(an_evaluation())
    foreign = replace(an_evaluation(), identifier=UUID(int=99))
    await evaluations.save(foreign)
    cases = [
        replace(
            a_trajectory_case(),
            identifier=UUID(int=100 + index),
            created_at=NOW + timedelta(days=index % 2),
            updated_at=NOW + timedelta(days=10 - index),
        )
        for index in range(3)
    ]
    for evaluation_case in cases:
        await evaluations.save_case(evaluation_case)
    await evaluations.save_case(
        replace(
            a_trajectory_case(),
            identifier=UUID(int=200),
            kind=EvaluationCaseKind.SINGLE_TURN,
            expected_steps=(),
            forbidden_steps=(),
        )
    )
    await evaluations.save_case(
        replace(a_trajectory_case(), identifier=UUID(int=201), evaluation_id=foreign.identifier)
    )
    stable = sorted(cases, key=lambda case: (case.created_at, case.identifier))
    expected = sorted(
        stable,
        key=lambda case: (
            case.created_at if sort_by is EvaluationCaseSortBy.CREATED_AT else case.updated_at
        ),
        reverse=order is SortOrder.DESC,
    )

    page = await evaluations.find_cases_page(
        ListEvaluationCasesQuery(
            evaluation_id=EVALUATION_ID,
            offset=1,
            limit=1,
            kind=EvaluationCaseKind.TRAJECTORY,
            sort_by=sort_by,
            order=order,
        )
    )

    assert page.data == (expected[1],)
    assert page.total == 3


@pytest.mark.parametrize("sort_by", list(EvaluationRunSortBy))
@pytest.mark.parametrize("order", list(SortOrder))
@pytest.mark.parametrize("by_case", [False, True], ids=["suite", "case-snapshot"])
async def test_when_runs_are_paged_expect_snapshot_scope_date_fallbacks_and_stable_order(
    repositories, sort_by: EvaluationRunSortBy, order: SortOrder, by_case: bool
) -> None:
    evaluations, runs = repositories
    await evaluations.save(an_evaluation())
    await evaluations.save_case(a_trajectory_case())
    snapshots = (a_trajectory_case(),)
    values = [
        (EvaluationRunStatus.CREATED, None, None, snapshots),
        (
            EvaluationRunStatus.COMPLETED,
            NOW + timedelta(days=4),
            NOW + timedelta(days=5),
            snapshots,
        ),
        (EvaluationRunStatus.RUNNING, NOW + timedelta(days=2), None, ()),
        (
            EvaluationRunStatus.COMPLETED,
            NOW + timedelta(days=4),
            NOW + timedelta(days=5),
            snapshots,
        ),
    ]
    evaluation_runs = [
        replace(
            a_run(),
            identifier=UUID(int=100 + index),
            status=status,
            created_at=NOW + timedelta(days=index % 2),
            started_at=started,
            finished_at=finished,
            case_snapshot=cases,
        )
        for index, (status, started, finished, cases) in enumerate(values)
    ]
    for run in evaluation_runs:
        await runs.save(run)
    foreign = replace(an_evaluation(), identifier=UUID(int=99))
    await evaluations.save(foreign)
    await runs.save(
        replace(
            a_run(),
            identifier=UUID(int=200),
            evaluation_id=foreign.identifier,
            snapshot=foreign,
            case_snapshot=(),
        )
    )
    selected = [run for run in evaluation_runs if not by_case or run.case_snapshot]
    stable = sorted(selected, key=lambda run: (run.created_at, run.identifier), reverse=True)
    expected = sorted(
        stable,
        key={
            EvaluationRunSortBy.CREATED_AT: lambda run: run.created_at,
            EvaluationRunSortBy.STARTED_AT: lambda run: run.started_at or run.created_at,
            EvaluationRunSortBy.FINISHED_AT: lambda run: run.finished_at or run.created_at,
            EvaluationRunSortBy.STATUS: lambda run: run.status.value,
        }[sort_by],
        reverse=order is SortOrder.DESC,
    )
    query = (
        ListEvaluationCaseRunsQuery(
            evaluation_id=EVALUATION_ID,
            case_id=CASE_ID,
            offset=1,
            limit=1,
            sort_by=sort_by,
            order=order,
        )
        if by_case
        else ListEvaluationRunsQuery(
            evaluation_id=EVALUATION_ID, offset=1, limit=1, sort_by=sort_by, order=order
        )
    )

    page = await runs.find_page(query)

    assert page.data == (replace(expected[1], summary=EvaluationRunSummary()),)
    assert page.total == len(selected)


async def test_when_case_and_status_filters_are_combined_expect_only_matching_historical_snapshots(
    repositories, integration_database: PostgresDatabaseConfiguration
) -> None:
    evaluations, runs = repositories
    await evaluations.save(an_evaluation())
    await evaluations.save_case(a_trajectory_case())
    matching = replace(a_run(), status=EvaluationRunStatus.COMPLETED)
    await runs.save(matching)
    await runs.save(replace(a_run(), identifier=UUID(int=100)))
    legacy = replace(a_run(), identifier=UUID(int=101))
    await runs.save(legacy)
    async with integration_database.session_factory() as session:
        record = await session.get(EvaluationRunRecord, legacy.identifier)
        assert record is not None
        record.snapshot = evaluation_to_payload(legacy.snapshot)
        await session.commit()
    await evaluations.save_case(replace(a_trajectory_case(), input="Changed after scheduling"))

    page = await runs.find_page(
        ListEvaluationCaseRunsQuery(
            evaluation_id=EVALUATION_ID,
            case_id=CASE_ID,
            offset=0,
            limit=20,
            status=EvaluationRunStatus.COMPLETED,
        )
    )

    assert page.data == (replace(matching, summary=EvaluationRunSummary()),)
    assert page.total == 1


@pytest.mark.parametrize("sort_by", list(EvaluationResultSortBy))
@pytest.mark.parametrize("order", list(SortOrder))
async def test_when_results_are_paged_expect_all_filters_inclusive_bounds_and_stable_order(
    repositories, sort_by: EvaluationResultSortBy, order: SortOrder
) -> None:
    evaluations, runs = repositories
    await evaluations.save(an_evaluation())
    await evaluations.save_case(a_trajectory_case())
    await evaluations.save_case(replace(a_trajectory_case(), identifier=UUID(int=99)))
    await runs.save(a_run())
    other_run = replace(a_run(), identifier=UUID(int=98))
    await runs.save(other_run)
    values = [
        (0.8, False, CASE_ID),
        (0.2, False, CASE_ID),
        (0.5, False, CASE_ID),
        (0.9, False, CASE_ID),
        (0.5, True, CASE_ID),
        (0.5, False, UUID(int=99)),
        (0.1, False, CASE_ID),
    ]
    results = [
        replace(
            a_result(),
            identifier=UUID(int=100 + index),
            score=score,
            passed=passed,
            case_id=case_id,
            attempt=index + 1,
            created_at=NOW + timedelta(days=index % 2),
        )
        for index, (score, passed, case_id) in enumerate(values)
    ]
    for result in results:
        await runs.save_result(result)
    await runs.save_result(
        replace(a_result(), identifier=UUID(int=200), run_id=other_run.identifier)
    )
    expected = sorted(
        results[:3],
        key={
            EvaluationResultSortBy.CREATED_AT: lambda result: result.created_at,
            EvaluationResultSortBy.SCORE: lambda result: result.score,
            EvaluationResultSortBy.ATTEMPT: lambda result: result.attempt,
        }[sort_by],
        reverse=order is SortOrder.DESC,
    )

    page = await runs.find_results_page(
        ListEvaluationRunResultsQuery(
            run_id=RUN_ID,
            offset=1,
            limit=1,
            sort_by=sort_by,
            order=order,
            passed=False,
            case_id=CASE_ID,
            min_score=0.2,
            max_score=0.8,
        )
    )

    assert page.data == (expected[1],)
    assert page.total == 3


async def test_when_score_bounds_are_zero_expect_zero_score_and_false_filter_preserved(
    repositories,
) -> None:
    evaluations, runs = repositories
    await evaluations.save(an_evaluation())
    await evaluations.save_case(a_trajectory_case())
    await runs.save(a_run())
    expected = replace(a_result(), score=0, passed=False)
    await runs.save_result(expected)
    await runs.save_result(replace(expected, identifier=UUID(int=100), attempt=2, passed=True))
    await runs.save_result(replace(expected, identifier=UUID(int=101), attempt=3, score=0.1))

    page = await runs.find_results_page(
        ListEvaluationRunResultsQuery(
            run_id=RUN_ID, offset=0, limit=20, passed=False, min_score=0, max_score=0
        )
    )

    assert page.data == (expected,)
    assert page.total == 1


@pytest.mark.parametrize("order", list(SortOrder))
async def test_when_attempts_errored_expect_status_filter_scores_null_last_and_run_summary(
    repositories, order: SortOrder
) -> None:
    evaluations, runs = repositories
    await evaluations.save(an_evaluation())
    await evaluations.save_case(a_trajectory_case())
    await runs.save(a_run())
    passed = a_result()
    failed = replace(a_result(), identifier=UUID(int=100), attempt=3, score=0.3, passed=False)
    errored = replace(an_errored_result(), identifier=UUID(int=101))
    for result in (passed, errored, failed):
        await runs.save_result(result)

    errored_page = await runs.find_results_page(
        ListEvaluationRunResultsQuery(
            run_id=RUN_ID, offset=0, limit=20, status=EvaluationResultStatus.ERROR
        )
    )
    by_score = await runs.find_results_page(
        ListEvaluationRunResultsQuery(
            run_id=RUN_ID, offset=0, limit=20, sort_by=EvaluationResultSortBy.SCORE, order=order
        )
    )
    run_page = await runs.find_page(
        ListEvaluationRunsQuery(evaluation_id=EVALUATION_ID, offset=0, limit=20)
    )

    assert errored_page.data == (errored,)
    assert errored_page.total == 1
    assert by_score.data[-1] == errored
    assert run_page.data[0].summary == EvaluationRunSummary(passed=1, failed=1, errored=1)


async def test_when_offset_exceeds_total_expect_empty_pages_with_matching_totals(
    repositories,
) -> None:
    evaluations, runs = repositories
    await evaluations.save(an_evaluation())
    await evaluations.save_case(a_trajectory_case())
    await runs.save(a_run())
    await runs.save_result(a_result())

    pages = [
        await evaluations.find_page(ListEvaluationsQuery(offset=20, limit=5)),
        await evaluations.find_cases_page(
            ListEvaluationCasesQuery(evaluation_id=EVALUATION_ID, offset=20, limit=5)
        ),
        await runs.find_page(
            ListEvaluationRunsQuery(evaluation_id=EVALUATION_ID, offset=20, limit=5)
        ),
        await runs.find_page(
            ListEvaluationCaseRunsQuery(
                evaluation_id=EVALUATION_ID, case_id=CASE_ID, offset=20, limit=5
            )
        ),
        await runs.find_results_page(
            ListEvaluationRunResultsQuery(run_id=RUN_ID, offset=20, limit=5)
        ),
    ]

    assert all(page.data == () and page.total == 1 for page in pages)
    assert all((page.offset, page.limit) == (20, 5) for page in pages)


async def test_when_a_write_occurs_between_count_and_page_expect_one_consistent_snapshot(
    repositories, monkeypatch: pytest.MonkeyPatch
) -> None:
    evaluations, _ = repositories
    original = an_evaluation()
    await evaluations.save(original)
    execute = AsyncSession.execute
    inserted = False

    async def insert_after_count(self, statement, *args, **kwargs):
        nonlocal inserted
        result = await execute(self, statement, *args, **kwargs)
        if not inserted and "count(" in str(statement):
            inserted = True
            await evaluations.save(replace(original, identifier=UUID(int=100), name="New suite"))
        return result

    monkeypatch.setattr(AsyncSession, "execute", insert_after_count)

    page = await evaluations.find_page(ListEvaluationsQuery(offset=0, limit=20))

    assert inserted
    assert page.data == (original,)
    assert page.total == 1
    assert (await evaluations.find_page(ListEvaluationsQuery(offset=0, limit=20))).total == 2
