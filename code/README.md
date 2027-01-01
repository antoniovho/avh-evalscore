# Evalscore Backend

Python backend for authoring deterministic LLM evaluation suites and executing
them asynchronously. The source OpenAPI contract is maintained in the
[`antoniovho/app-devtools`](https://github.com/antoniovho/app-devtools)
repository, under `apis/avh-evalscore/rest`.

The backend and web workspace currently consume published contract **0.9.0**.
For UI workflows and local demos, see the [user guide](../docs/user-guide.md).
Backend package version (`pyproject.toml`) and contract version are independent.
For consumers: [startup](../docs/getting-started.md),
[every endpoint with request/response examples](../docs/api/index.md),
[model fields](../docs/api/schemas.md), and a
[complete executable walkthrough](../docs/backend-walkthrough.md).

The architecture keeps pure domain models in `domain/model/`, input and output ports
in `application/ports/`, use-case implementations in `application/use_cases/`,
and integrations in `infrastructure/adapters/`. No company framework is used.

Domain models are grouped by Evalscore functionality:

- `domain/model/evaluations/`: evaluation definitions, target/judge configuration,
  cases, and trajectory expectations.
- `domain/model/evaluation_runs/`: evaluation runs, their lifecycle, results,
  and trajectory checks.
- `domain/model/traces/`: provider-neutral execution traces and invocation results.
- `domain/model/exceptions/`: one exception per file, with direct module imports.

The Opyoid composition module remains at `domain/domain_module.py`; application
ports and use cases stay outside the pure model.

The application layer follows the same functional grouping:

- `application/commands/evaluations.py`: immutable creation and update inputs.
- `application/queries/evaluations.py` and `application/queries/evaluation_runs.py`:
  immutable `List*Query` inputs, sort enums, and typed page outputs.
- `application/ports/input/evaluations/` and
  `application/ports/input/evaluation_runs/`: one inbound `...Port` protocol per
  file, implemented by the corresponding application use case.
- `application/ports/output/persistence/evaluations/evaluation_repository_port.py` and
  `application/ports/output/persistence/evaluation_runs/evaluation_run_repository_port.py`:
  one cohesive repository contract per feature, retaining its related methods.
- `application/ports/output/providers/` and `application/ports/output/system/`:
  one outbound protocol per file for provider integrations, the clock, and
  identifier generation. Infrastructure adapters implement these contracts.
- `application/use_cases/evaluations/` and `application/use_cases/evaluation_runs/`:
  one implementation per file, with explicit dependency injection.

Ports remain in the application layer and are imported from their defining
modules, without package-level re-exports. Separating files does not mean
splitting cohesive repository contracts into one interface per operation.

REST mappers build commands and query objects, including HTTP enum conversion
and pagination defaults. Controllers only map inputs, delegate to application
ports, and map responses. All five list use cases retain ownership/existence
checks and query validation, then delegate their typed query to a paginated
persistence port. PostgreSQL applies filters, whitelisted ordering, counts, and
`OFFSET/LIMIT` before records are mapped to domain objects. Count and page reads
share a short `REPEATABLE READ` transaction so concurrent writes cannot produce
an inconsistent total. Stable tie ordering, null-date fallbacks, inclusive score
bounds, and historical case-snapshot membership are preserved.

Evaluation name filtering uses PostgreSQL `ILIKE` on the original `name`, treating
SQL wildcard characters literally. As in the reference project's repositories,
name ordering uses the mapped column directly and follows the database collation;
creation time and identifier retain stable tie ordering. No derived name column
is stored. Filtering follows PostgreSQL's locale rules, not Python's `str.casefold()`
equivalences.

Unpaged case/result reads remain available where scheduling, processing, and
retrieving a complete run require them; public collection queries never use
those reads to paginate in memory.
Simple identifier-only operations do not require artificial command/query
wrappers. `application/services/availability.py` contains availability values, not an
application service. No application listing helpers or pass-through services
are needed.

Deterministic trajectory matching lives in
`domain/model/evaluation_runs/trajectory_checker.py`. The processing use case
orchestrates providers and persistence, then applies this pure domain rule.
Ordered expectations consume distinct trace steps as a subsequence; unordered
expectations check presence. Forbidden steps fail either mode, and a missing
trace is an explicit failed check.

Each attempt is persisted with a status and one `metricScores` entry per
scorecard metric (score, verdict, reasoning, judge cost and its own judge
trace). An attempt is `PASSED` only when every metric meets its threshold and,
for trajectory cases, the trajectory check passes; a failed trajectory keeps the
aggregate score and only sets the verdict to failed. The attempt `score` is the
weight-averaged metric score and is informational: it never decides the verdict.
When the target invocation or any metric raises, the attempt is stored as
`ERROR` with an `error_code` (`TARGET_INVOCATION_ERROR` or
`EVALUATION_ENGINE_ERROR`), a message bounded to 1,000 characters, no
score/verdict/reasoning, and whatever target evidence was already gathered.
Metrics whose case requirements are missing (for example `expectedOutput` for
`EXACT_MATCH`) fail as `CASE_REQUIREMENTS_NOT_MET` before calling a judge.
A failing attempt never fails the run: the run finishes `COMPLETED` and its
`summary` counts passed, failed and errored attempts. `FAILED` is reserved for
run-level failures (unavailable configuration, persistence errors). Cases run in
an `asyncio.TaskGroup`, so such a failure cancels every sibling case before the
run is marked `FAILED`; no provider call outlives its run.

Domain failures inherit from `DomainException` and expose a stable `code`, an
`origin`, a safe `error_description`, and optional `provider_name` metadata.
Provider metadata is separate from the exception message and is not included
in HTTP problem responses. The `DomainError` catalog in
`domain/model/exceptions/error_codes_enum.py` defines codes and default messages;
missing-entity errors build contextual messages from the entity name,
identifier, and optional scope instead of accepting a preformatted description.
Invalid run transitions similarly build their message from the current and
target statuses, including attempts to cancel terminal runs.
`error_origin_enum.py` defines `USER`, `INTERNAL`, and `PROVIDER`. Domain
validation (`ValidationError`, kept for user-provided configuration and cases),
missing-judge (`JudgeRequiredError`), missing-entity, and run-transition failures
are user-origin errors; unavailable evaluation providers are provider-origin
errors. Evaluation results and traces are produced by the target, the engine and
the judge, so their invariants raise internal-origin
`InvalidEvaluationResultError` and `InvalidEvaluationTraceError`. Custom
descriptions remain the exception message. The REST mapper translates validation
and missing-judge errors to 422, missing entities to 404, run-transition
conflicts to 409, provider failures to 502, and internal failures to 500. Only user-origin descriptions are exposed
to clients; provider and internal failures receive generic details.

DeepEval is the evaluation engine, pinned to the 4.3 minor because metric
semantics and internals change between minors. An evaluation defines a
`scorecard`: 1 to 100 metrics, each with a unique `id`, a `kind`, typed
`params`, a `weight` and a `threshold`, plus an optional `judge`. The catalog
in `domain/model/evaluations/metric_catalog.py` declares 24 single-turn,
RAG, safety and conversational metrics (`GET /v1/catalog/metrics` exposes their
parameters, case requirements and `requiresJudge`). `EXACT_MATCH` and
`PATTERN_MATCH` are deterministic; every other metric requires the judge, and a
scorecard that needs one without defining it is rejected with 422
`/problems/judge-required`. Each judged
metric gets its own judge instance so traces and costs are attributed per
metric. Every metric scores in the same direction: 1 is a pass and `threshold`
is the minimum passing score (`TOXICITY` 0.8 means "at most 20% violations").
DAG and agentic metrics are out of scope for this phase.

Evaluation cases can also carry optional `variables` (up to 100 JSON values),
`context` and `retrievalContext` (up to 100 passages of 1 to 50,000
characters), `expectedTools` (up to 100 tool names with optional JSON
arguments) and `tags` (up to 50 unique labels). Non-finite numbers are rejected
because PostgreSQL JSONB cannot store them, and JSON values may nest at most 32
levels deep. `context` and `retrievalContext`
are passed to DeepEval test cases (and to `G_EVAL` parameters when present) so
RAG metrics can use them; migration `0003` adds the columns with empty defaults.

`POST /v1/evaluations/{id}/cases:import` appends cases from a JSON Lines
document (`application/x-ndjson`, one create-case object per line, blank lines
and a UTF-8 BOM ignored) and `GET /v1/evaluations/{id}/cases:export` returns
the cases in the same format, so an export can be imported into another
evaluation. The import is atomic: malformed JSON lines fail with 400, records
that are not valid cases fail with 422, and both list every failing
`lineNumber` without echoing submitted values. Documents above 5 MiB or 1,000
records fail with 413 (`ImportBodyLimitMiddleware` stops reading the body at the
limit), and any other content type fails with 415. Imported cases keep the
document order. Framework HTTP errors (unknown routes, 405, 415) are also
returned as `application/problem+json`, keeping framework headers such as
`Allow`.

The judge comes from a judge profile (`PROVIDERS_JUDGE_PROFILES`) whose
`provider` is `LITELLM`, `OPENAI`, `AZURE_OPENAI` or `OLLAMA`.
`infrastructure/adapters/output/providers/deepeval/judge_models.py` resolves the
profile to the matching DeepEval model, so DeepEval no longer depends on
LiteLLM. Every judge records the same sanitized judge trace: one `MODEL` step per
generation with token usage and, when the model price is known, its cost
(Ollama reports zero cost). Judge profiles are separate from LiteLLM target
profiles: an existing configuration that used a `PROVIDERS_LITELLM_PROFILES`
entry as judge must add an equivalent `LITELLM` judge profile.

An `OLLAMA` judge profile can set a positive `max_tokens` to bound each generation
through Ollama's `num_predict` option. Omit it to preserve the model's default.
The root local demo sets 1024 tokens per judge call while keeping long CPU timeouts.

Provider profiles reference only runtime secrets. Evaluation definitions persist
a profile name and model, never API keys or raw endpoints.

With a LiteLLM profile that defines a gateway (`api_base`), the target or judge
model is the gateway model name exactly as its `/v1/models` lists it; Evalscore
calls it through LiteLLM's `litellm_proxy/` route so the gateway receives that
name unchanged. Without `api_base` the model is a LiteLLM provider route such as
`openai/gpt-4.1-mini`.

Model catalogues are read per provider (`ProviderProfileCatalogAdapter`):
OpenAI-compatible `/v1/models` for LiteLLM gateways, AILLM Runtime and OpenAI,
`/api/tags` for Ollama, and the configured `deployments` for Azure OpenAI.
Profiles without a catalogue (a LiteLLM profile without gateway URL, an Azure
profile without deployments, HTTP targets) are reported as `UNKNOWN`. The same
catalogues are exposed by `GET /v1/catalog/judge-profiles/{profile}/models` and
`GET /v1/catalog/target-profiles/{kind}/{profile}/models`, and checked when a
suite is created or updated and again immediately before a run: a model that a
reachable provider does not list makes the configuration unavailable.

Trace steps carry `id`/`parentId` (AILLM Runtime tool calls hang from the model
step that requested them), `status`/`error`, token `usage`, `costUsd`, `ttftMs`
and `toolCalls`. LiteLLM targets are priced with LiteLLM's model cost map, AILLM
Runtime with the `x-litellm-response-cost` header when present, and HTTP targets
report these fields in their envelope. Each result exposes `usage.target` and
`usage.judge` totals computed from its traces.

`GET /health/live` and `GET /health/ready` (database check, `503` when down) are
unauthenticated. `CORS_ALLOWED_ORIGINS` enables CORS for browser clients.

Every LiteLLM target invocation persists a sanitized `MODEL` trace step:
the OpenAI-compatible request (`model` and `messages`) and normalized response
(including any tool calls) are stored as evaluation evidence. HTTP targets can
return their complete multi-step trace envelope, including `MODEL`, `TOOL`, and
`AGENT` steps. This is the same request/response trace principle used by the
local playground, but modelled as a provider-neutral domain artifact so that
trajectory, tool-use, skills, and orchestration checks do not depend on a UI.
An `AILLM_RUNTIME` target profile additionally performs the runtime's complete
`tools/list → chat/completions → tools/call → chat/completions` loop and stores
the resulting `AGENT`, `MODEL`, and `TOOL` evidence. Its virtual key is read
only from `PROVIDERS_AILLM_RUNTIME_PROFILES`.

Prompts are versioned in a local registry (`/v1/prompts`). A prompt has a
unique name (409 on conflict) and immutable versions numbered from 1. Each
version keeps chat `messages` whose content may use `{{variable}}`
placeholders, the derived `variables`, a `contentSha256`, its `origin`, optional
`notes` and the authenticated subject as `author`. Prompts published by the
LiteLLM proxy of a target profile can be browsed read-only through
`GET /v1/catalog/target-profiles/{kind}/{profile}/prompts[/{promptId}]`
(`LiteLLMPromptRegistryAdapter`, 502 when the proxy fails).

A `LITELLM` target may reference a prompt with `{source, promptId, version?}`.
Scheduling a run resolves it once: the version is pinned (latest when omitted),
every case must provide the variables of a `LOCAL` prompt (422 otherwise) and
the run stores the resolved `promptSnapshot` inside its snapshot JSONB, so later
versions never change a past run. `LOCAL` prompts are rendered and sent before
the case messages; `LITELLM` prompts are forwarded to the proxy through
`extra_body` (`prompt_id`, `prompt_version`, `prompt_variables`). Migration
`0004` adds the `prompts` and `prompt_versions` tables.

Target outputs, target traces, and judge traces are persisted in full after
credential redaction. A storage safety limit (`TRACE_MAX_FIELD_CHARS`, default
1,000,000 characters per output or step input/output) cuts larger values with a
`…[truncated]` marker and flags them (`output_truncated`, step `truncated`).
A trace may contain at most 1,000 steps; an HTTP target returning more produces
an `ERROR` attempt. Run and result listings return previews of at most 5,000
characters per field with the same flags, and
`GET /v1/evaluation-runs/{runId}/results/{resultId}/trace` returns the complete
persisted output and traces of one attempt.

The public application mounts the generated `avh_evalscore_server` routers.
`EvaluationsController` and `EvaluationRunsController` implement their base
interfaces and delegate only to application ports. `EvaluationRestMapper` and
`EvaluationRunRestMapper` explicitly map their respective generated transport
types to application inputs and domain values.
The generated routers are mounted directly with FastAPI `include_router`.
The generated `RootModel` types handle `oneOf` request and response JSON
without exposing wrapper metadata, while native validation preserves omitted
fields in partial updates.

REST exception handling lives in
`infrastructure/adapters/input/rest/exceptions/`: `exception_handler.py` registers
domain, request-validation, and unexpected-exception handlers. The mapper builds
`application/problem+json` responses using the generated `ErrorDetails` model,
problem types, and opaque occurrence URNs. Domain and request-validation logs
include that occurrence identifier; unexpected failures log their traceback
server-side and return a generic 500 response. Request-validation failures remain
422 and never reflect raw input values; checks the generated models cannot express
(an explicit `null` for a required PATCH field, `minScore` above `maxScore`) are
raised by the REST mappers as the same request-validation problem. The application factory only registers
the handlers.

Infrastructure adapters follow the functional grouping without mixing input
and output boundaries:

- `infrastructure/adapters/input/rest/evaluations/`: evaluation and case
  controllers and transport mapping.
- `infrastructure/adapters/input/rest/evaluation_runs/`: run and result
  controllers and transport mapping.
- `infrastructure/adapters/input/rest/traces/`: shared trace and step-expectation
  serialization.
- `infrastructure/adapters/input/rest/catalog/` and `rest/health/`: catalog and
  health controllers, backed by `application/use_cases/catalog/` and
  `application/use_cases/health/`.
- `infrastructure/adapters/input/rest/common/`: generic incoming enum/order
  conversion. Exception handling remains transverse in
  `rest/exceptions/`, rather than belonging to either feature.
- `infrastructure/adapters/output/persistence/evaluations/` and
  `infrastructure/adapters/output/persistence/evaluation_runs/`: each feature's
  `evaluation_repository.py` or `evaluation_run_repository.py` and persistence
  mapper. Repository implementations retain their `Postgres...Repository` names.
  Shared trace/value mapping lives in `persistence/common/`.
- `infrastructure/adapters/output/providers/`: integrations grouped into
  `litellm/`, `http/`, `aillm_runtime/`, `deepeval/` (metrics and per-provider judge
  models) and `catalog/` (profile listings and live model catalogues);
  `availability_adapter.py` preflights judge and target models through the catalog. Integration classes use the
  `Adapter` suffix and their modules use `_adapter.py`, such as
  `LiteLLMTargetInvokerAdapter` in `litellm/target_invoker_adapter.py`. The
  `ProviderTargetInvokerResolverAdapter` in `target_invoker_resolver_adapter.py`
  selects between integrations; `providers/common/` holds shared configuration,
  message preparation, and trace sanitization. Helpers, mappers, ORM models,
  configuration, and system services keep names describing their own roles.

Persistence `models.py` and `database.py` remain shared: ORM table registration,
relationships, and session configuration belong to the same database boundary.
Opyoid bindings and bootstrap reference the concrete functional modules.
Unit tests mirror these adapter packages.

A background worker runs in the ASGI process and claims scheduled evaluation
runs from PostgreSQL.

## Local setup

### Prerequisites

- Python 3.12 or later, managed with [uv](https://docs.astral.sh/uv/)
- Docker Compose for the local PostgreSQL instance

### Configure and start PostgreSQL

Create the local configuration from the example. It is preconfigured for the
local Compose database. Replace the OIDC and provider placeholders before
making authenticated requests or executing an evaluation.

```bash
cp .env.example .env
cd resources/compose
docker compose up -d
docker compose ps
cd ../..
make migrate
```

The schema is managed by Alembic migrations in `migrations/versions/`.
`make migrate` (`alembic upgrade head`) applies them using the `DATABASE_*`
settings; Alembic keeps its version table in the `avh_evalscore_v1` schema. The
application never creates or migrates tables at runtime: deployments run the same
command as a job before starting new instances. The Compose connection settings
and reset procedure are documented in
[`resources/compose/README.md`](resources/compose/README.md).

To change the schema, update the SQLAlchemy DTOs, then add a revision with
`make revision m="describe the change"` and write its `upgrade` and `downgrade`.
Never edit an applied revision. `alembic check` and the
`tests/integration/test_migrations.py` integration test fail when the ORM
metadata and the migrated schema differ.

### Install and run the API

```bash
uv sync --extra dev
uv run uvicorn evalscore.main:create_application --factory --host 127.0.0.1 --port 8080
```

The service exposes its command routes under `/v1`. Its interactive OpenAPI
documentation is available at <http://127.0.0.1:8080/docs> and ReDoc at
<http://127.0.0.1:8080/redoc>. Every API request requires a bearer token
accepted by the configured JWT issuer, audience, and JWKS endpoint. For local
development without an OIDC provider, set `AUTH_MOCK_ENABLED=true`: bearer
syntax is still required, but the token is not verified and requests use
`AUTH_MOCK_SUBJECT` (default: `local-user`). Never enable this mode outside
local development.

`PROVIDERS_LITELLM_PROFILES`, `PROVIDERS_HTTP_TARGET_PROFILES`, and
`PROVIDERS_AILLM_RUNTIME_PROFILES` are JSON maps. See `.env.example` for their
shape; supply real credentials through the local environment or deployment
secret store.

## Contract and generated server

The generated package in `generated/avh_evalscore_server/` is an implementation
detail of the versioned OpenAPI contract. Do not edit its generated router or
model files manually. When a new `avh-evalscore` contract release is available,
update the version, tag, artifact checksum in `pyproject.toml`, then run:

```bash
uv run --no-sync contract-sync avh-evalscore
uv run --no-sync generate-source --rest-server --api avh-evalscore-server
uv lock
uv sync --extra dev
```

The handwritten REST controllers and transport/domain mappers belong under
`evalscore/infrastructure/adapters/input/rest/`; they consume the regenerated
API base interfaces.

Phase 5 can be reviewed before publishing a contract release. The checked-in
bundle and its SHA-256 in `pyproject.toml` are the generation input. Run
`uv run generate-source --rest-server --api avh-evalscore-server` directly;
the toolkit verifies the checksum before generating. CI uses the same flow.
The contract source is in app-devtools PR #94; bundle it with Redocly 2.53.3
and update the checksum when changing that source.

The toolkit is pinned to the immutable `v0.4.0` release in `pyproject.toml`
and `uv.lock`, covering UUID HTTP parsing and OpenAPI nullability in responses.
No manual edits to generated files or local toolkit override are required.
After changing the toolkit
dependency, run `uv sync --locked --extra dev` before generating so the installed
version matches the lockfile.

The generator uses `sourceFolder = "."` to keep the Python package at the
generated project root. Unlike an empty string, this produces valid setuptools
package-discovery paths and avoids an empty `egg_base` during packaging.
Verify the generated package's source distribution and wheel with:

```bash
uv build generated/avh_evalscore_server
```

The checked-in contract and generated server are `0.7.0` (local phases 6–7 bundle). Evaluations carry a
`scorecard` instead of the former single `evaluator`; migration `0002` turns
existing evaluations, run snapshots and results into single-metric scorecards
(downgrade is refused once a scorecard has no judge or other than one Phase 1
metric). Migration `0003` adds the optional case details. Results expose `metricScores` with each metric's judge trace preview,
and the trace endpoint returns the complete `metricTraces`. Results also expose `status`,
`errorCode` and `errorMessage` (filterable by `status`), and runs expose a
`summary` of attempt outcomes. Listings return 5,000-character previews of
outputs and trace steps; the trace endpoint returns their complete content.

Experiment arenas have a 14-minute execution deadline. On graceful worker
cancellation they become `FAILED`; work abandoned by a terminated process can
be reclaimed after a 15-minute lease. A superseded worker cannot overwrite the
new claim's state. A recovered arena is judged again, so a process crash can
repeat judge calls. These limits are defined in
`evalscore/domain/model/experiments/arena_execution.py`.

## Verification

The project Makefile provides the normal local checks:

```bash
make test
make lint
make verify
```

`make coverage` additionally produces terminal and XML coverage reports. The
unit suite covers domain invariants, use cases, model availability checks,
Opyoid bindings, lazy bootstrap, configuration, session lifecycle, repository
insert/update/read behavior, and the generated-transport boundary.

Mutation testing is available through `make mutation`. It selects only unit
tests and uses at most two worker processes. The development dependencies
include `mutmut` 3.x and pin pytest to 8.x because the current mutation runner
uses a pytest API removed in 9.x. A focused check of model-target serialization,
required-field validation, and HTTP error handlers can be run with:

```bash
uv run mutmut run --max-children 2 \
  'evalscore.infrastructure.adapters.input.rest.evaluations.evaluation_mapper.*to_evaluation__mutmut_*' \
  'evalscore.infrastructure.adapters.input.rest.evaluations.evaluation_mapper.*x__required__mutmut_*' \
  'evalscore.infrastructure.adapters.input.rest.exceptions.exception_handler.*' \
  'evalscore.infrastructure.adapters.input.rest.exceptions.exception_mapper.*'
```

Focused mutation results do not represent the whole application's mutation
coverage. Generated mutation workspaces are ignored under `mutants/`.

Database integration tests are opt-in and refuse to run unless the configured
database name ends in `_test`. Create a dedicated local database, then run:

```bash
cd resources/compose
docker compose exec postgres createdb -U postgresqldba evalscore_test
cd ../..
export EVALSCORE_INTEGRATION_DATABASE_URL='postgresql+asyncpg://postgresqldba:admin@localhost:55435/evalscore_test'
make integration
```

The integration fixture creates and removes `avh_evalscore_v1` inside that
dedicated database for each test. Each scenario runs against both SQLAlchemy
metadata and the versioned Compose initialization SQL. It never uses the
development database named `evalscore`. The test database must be exclusive
to this suite; do not run concurrent pytest processes against it.

The integrations cover PostgreSQL constraints, immutable results, atomic
concurrent run claims, and the complete HTTP lifecycle. HTTP tests start the
real ASGI application's lifespan and worker, mount the generated FastAPI
routers, and use real PostgreSQL repositories. They create an evaluation and
trajectory case, execute a run, read results and traces, exercise pagination
and partial updates, and cancel a running case execution. The lifecycle is
verified with HTTP and LiteLLM targets and with AILLM Runtime targets using
judged, mixed and judge-less scorecards; run snapshots and per-metric judge
traces are checked after persistence. JSONL import/export is exercised end to
end, including the 400, 413, 415 and 422 rejections, which add no cases.
Migration tests upgrade Phase 1 rows to scorecards and back, and add and drop
the case detail columns. Invalid configurations are rejected without creating an
evaluation. JWT validation and
external availability/target/judge adapters are replaced only in the tests;
no LiteLLM, DeepEval, AILLM Runtime, or JWKS service is contacted.


### Phase 6: reliability and human calibration

- `GET /v1/evaluation-runs/{runId}/reliability?k=2` returns case-level and equally
  case-weighted pass@k / pass^k estimates, sampling without replacement. ERROR attempts
  count as failures; `k` exceeding any case's persisted attempts returns 422.
- `PUT`, `GET`, `DELETE /v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}`
  manage one current annotation per metric. PUT replaces it atomically, including clearing
  omitted fields. Supply `passed`, `score` (0–1), or both, and an optional comment.
  Annotations do not change immutable results. All operations require a COMPLETED run.
- `GET /v1/evaluation-runs/{runId}/calibration` reports confusion counts, observed
  agreement, Cohen kappa, Spearman correlation with average tied ranks and a suggested
  threshold per snapshotted metric. Explicit labels drive agreement; human scores drive
  correlation. Errored judge metrics are counted as excluded. Undefined statistics are null.
- `GET /v1/evaluations/{evaluationId}/calibration` aggregates annotated COMPLETED runs
  with the same scorecard as the current evaluation. `excludedRunIds` makes incompatible
  historical evidence visible. Change the evaluation scorecard and old evidence remains
  accessible through run-level calibration.

Threshold suggestions maximize agreement **on the annotated sample**, not on held-out data.
They are advisory and never update the scorecard or gate policy. Ties prefer the candidate
closest to the configured threshold, then the lower candidate. Candidates include 0, 1,
the configured threshold and both representable sides of each observed score boundary.

Apply migration `0007` before starting the new backend. `make demo && make seed` checks
phase 6 using explicitly synthetic annotations copied from the judge, including replacement
and deletion. Those demo labels demonstrate the workflow; they are not human validation.

Phase 6 introduced the 0.7.0 extensions, included in the published 0.9.0 contract
currently pinned by this project.



### Phase 7: CI gating CLI

Install with `uv sync --locked` from `code/`. Configure `EVALSCORE_API_URL` (defaults to
`http://localhost:8080`) and `EVALSCORE_TOKEN` in the environment. The evaluation must have
an existing gate policy; the CLI checks for it before scheduling a run.

```bash
uv run --locked evalscore gate --evaluation EVALUATION_UUID --wait --timeout 600
uv run --locked evalscore gate --evaluation EVALUATION_UUID --wait \
  --prompt-ref '{"source":"LOCAL","promptId":"PROMPT_UUID","version":1}'
```

`--prompt-ref` accepts the contract's PromptRef JSON (`LOCAL` or `LITELLM`). It overrides
only the new run's prompt; the service resolves and pins its version before scheduling.
The shared evaluation remains unchanged. Overrides require a LITELLM target.

With `--wait`, stdout contains the REST gate verdict as JSON. Exit codes:

| Code | Meaning |
| --- | --- |
| 0 | Gate PASS, or run accepted when `--wait` was omitted |
| 1 | Gate FAIL, or run FAILED/CANCELLED |
| 2 | Invalid CLI input, missing token, HTTP/transport error or malformed response |
| 3 | Waiting or request timeout |
| 130 | Interrupted locally |

Always use `--wait` in CI. Without it, `gateChecked: false` explicitly marks scheduling
success only. Errors go to stderr; API error bodies and authentication tokens are not
printed. The REST policy defines the verdict, including its SKIPPED checks. Timeout or
interruption does not cancel an already accepted durable run.

The total budget defaults to 600 seconds and polling to 2 seconds; both are configurable
with `--timeout` and `--poll-interval`. See `../docs/examples/evalscore-gate.yml` for a
GitHub Actions example using repository variables/secrets and safely quoted input values.
The demo invokes the installed CLI against the running API and verifies a prompt-v1 run
while the evaluation keeps prompt v2.

Phase 7 extends the phase 6 contract. Both are included in the published 0.9.0
contract currently pinned by this project.

### Phase 8: prompt optimization

Apply migration `0008` before starting the API. Its supervised worker processes durable
GEPA jobs independently of evaluation runs and experiment arenas.

Create a job with `POST /v1/prompt-optimizations`:

```json
{
  "sourceRunId": "COMPLETED_RUN_UUID",
  "metricIds": ["accuracy"],
  "iterations": 3,
  "maxCandidates": 3,
  "randomSeed": 42
}
```

The completed source run supplies the immutable evaluation, full dataset, target,
scorecard and LOCAL prompt snapshot. At least two distinct cases must have a failed
selected metric; provider errors alone are not optimization examples. Omit `metricIds`
to select the whole scorecard. A scorecard judge is required even for deterministic
metrics: GEPA uses that configured judge for reflection and mutation, with no default
OpenAI model. Remote registry prompts must first be imported as LOCAL messages so the
optimizer does not guess the remote template's rendering semantics.

Poll `GET /v1/prompt-optimizations/{id}` for PENDING → RUNNING → COMPLETED/FAILED. List
jobs with `GET /v1/prompt-optimizations?evaluationId=...`, using offset/limit/order.
Iterations are bounded to 1–10, candidates to 1–5 and execution to 30 minutes. An expired
claim can be recovered after 31 minutes; stale workers cannot publish results. Shutdown,
timeout and provider errors produce safe terminal failures. Credentials and provider
error bodies are not included in the response.

Candidates are published atomically as immutable versions of a new LOCAL prompt with
`origin=OPTIMIZER`. The original prompt and evaluation are unchanged. Invalid mutations
that alter template variables are not invoked or published. If no valid alternative
survives, the base prompt is retained with `changedFromBase=false`. GEPA proposes up to
`maxCandidates` distinct candidates; an improvement is never assumed or auto-promoted.

Compare the candidates with `POST /v1/prompt-optimizations/{id}/experiments`:

```json
{"name": "Base versus GEPA candidates", "repetitions": 1}
```

This schedules a baseline and one run per candidate using the **original full dataset
and scorecard**, including cases outside the failed-case training subset. Later edits
to the shared evaluation do not affect the experiment. Read its standard leaderboard
when complete. Repeated POSTs create separate experiments. Use held-out cases for an
independent generalization assessment; the original dataset is not a holdout set.

`make demo && make seed` now also creates a deliberately failing exact-match suite,
runs real GEPA through Ollama/LiteLLM, checks candidate origins and change flags, verifies
that the evaluation kept its base prompt, then waits for the candidate experiment and
its leaderboard. Quality FAIL is valid evidence; execution ERROR fails the demo.

The checked-in bundle comes from published **avh-evalscore-api-v0.9.0**; its version
and SHA-256 are pinned in `pyproject.toml`. Use the contract synchronization commands
above when adopting a release. A contract PR can still be tested before publication:
generate from its locally bundled YAML with the corresponding checksum, without
running `contract-sync` (which fetches the configured published release). Restore
the published version/checksum together when the reviewed contract is released.
