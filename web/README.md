# Evalscore web

The frontend lives beside the backend in this repository. W1 and W2 provide a
responsive workspace, light/dark theme, evaluation and scorecard authoring,
single-turn/multi-turn/trajectory cases, JSONL import/export, execution and
cancellation, result filtering, complete traces and decision evidence. Run history
includes pass-rate trends and baseline management. Counts come from the API; no
demo data is bundled into the application. W3 adds experiments and run comparisons;
W4 adds prompts and optimization, W5 human annotations/calibration, and W6 imported
traces and offline evaluation. See the [user guide](../docs/user-guide.md) for the
complete workflow and [the plan](../docs/plan.md) for review status.

Unknown scores and costs remain unknown; errors are distinct from failed metrics.
The evidence drawer labels expected output as the current case reference because
that endpoint does not expose an immutable case snapshot. Evaluation and prompt
snapshots shown on the run page are the persisted snapshots.

## Run locally

From the repository root:

```bash
make web
```

Open <http://localhost:5173>. This starts the API, database and frontend. Existing
evaluations (including those created by `make seed`) appear automatically. It does
not invoke an LLM. `make down` stops the web and demo profiles as well.

For hot reload, start the API with `make up`, then:

```bash
cd web
pnpm install --frozen-lockfile
pnpm dev
```

Use the Node and pnpm versions pinned in the root `.tool-versions`. Vite proxies
`/api` to `http://127.0.0.1:8080`; stop the Compose web service first if it occupies
port 5173. The production Nginx image proxies `/api` to `api:8080` on the Compose
network, so the browser uses the same origin and needs no additional CORS rule.

## Runtime configuration and authentication

`/config.json` is fetched and validated before the router or API queries mount.
The default enables local development authentication, accepted only when the
browser hostname is `localhost`, `127.0.0.1` or `[::1]`. It sends the development
Bearer token expected by the local API's `AUTH_MOCK_ENABLED=true` configuration.

Deployments must mount their own JSON at `/usr/share/nginx/html/config.json`:

```json
{
  "apiBaseUrl": "/api",
  "auth": {
    "mode": "oidc",
    "authority": "https://identity.example.org/realms/evalscore",
    "clientId": "evalscore-web",
    "scope": "openid profile"
  }
}
```

Register the frontend origin followed by `/` as the OIDC redirect URI and use a
public SPA client with Authorization Code + PKCE, without a client secret. The
provider must support browser token requests. Configure the backend to validate
tokens from the same issuer/audience and disable mock authentication. The client
uses the maintained OIDC libraries for protocol handling and session storage for
tokens. The local sign-out action removes the SPA session; it does not end the
identity provider's SSO session. Deploy behind HTTPS. The image is identical across
environments; runtime configuration is not cached. If the API is elsewhere, set
an absolute HTTP(S) `apiBaseUrl` and configure its CORS policy accordingly.

## Contract and generated code

`contract.json` pins the official `avh-evalscore-api-v0.9.0` release and SHA-256.
The verified bundle is committed for reproducible offline generation. Update the
pin deliberately when adopting a new release, then run:

```bash
pnpm contract:sync
pnpm api:generate
```

Orval generates typed React Query hooks, models and Zod schemas under
`src/api/generated/`. Do not edit them manually. `src/api/transport.ts` supplies the
runtime base URL and current Bearer token and preserves query cancellation. The
route tree is also generated. CI checks both outputs for drift.

## Validation

```bash
pnpm verify                       # Biome, unit/component tests, strict TS, build
pnpm exec playwright install chromium
pnpm test:e2e                     # desktop + mobile Chromium
```

Transport tests use MSW. Browser tests intercept only test requests and cover
API-backed rendering, pagination, search, empty/error/retry states, responsive
navigation, persistent theme, invalid configuration, the OIDC sign-in barrier and
authenticated session/local sign-out behavior.
W2 tests cover suite/case authoring, JSONL validation and downloads, run polling,
error results, cancellation, full trace inspection and baseline removal.
The backend integration suite stays in `code/`; these tests do not call paid models.
An actual OIDC deployment still needs its issuer/client configuration validated
against that environment.

The `Verify web frontend` workflow also builds the unprivileged Nginx image and
validates both Compose profiles. Generated files are excluded from formatting;
application code remains linted and type-checked.

For an opt-in smoke against the local demo stack (API, database, LiteLLM and local
model running, plus the built web image):

```bash
WEB_SMOKE_WRITE=1 pnpm test:live
```

Run all five live workflows with `WEB_SMOKE_WRITE=1 pnpm test:live:all`.
The runner stops on the first failure and waits 61 seconds between workflows:
they share the development identity and its 120 requests/minute API limit.
Start after other automated requests have finished. It retains synthetic data and
uses the local model for the evaluation, experiment, prompt and calibration demos.

This creates persistent synthetic suites/cases/runs, invokes `local-gateway` /
`local-model`, round-trips JSONL, sets/clears the baseline and checks desktop/mobile
evidence. It prints the created URLs and saves screenshots under `/tmp/evalscore-w2-*`.
Override `WEB_SMOKE_ORIGIN`, `WEB_SMOKE_PROFILE` and `WEB_SMOKE_MODEL` for a different
local setup. Normal CI browser tests use fixtures and do not invoke models.

## Experiments and comparisons (W3)

The experiment wizard selects a suite, defines 2–10 uniquely named variants and
reviews the workload before starting runs. Target options retain prompt references,
parameters and simulated tools; edit their JSON to compare prompt versions or
sampling settings. Model/profile discovery comes from the catalog. Optional arena
uses the suite judge. The review estimates attempt counts, not a dollar price that
the catalog does not provide.

Terminal experiments expose the server leaderboard: confidence intervals, pass@k,
pass^k, Elo (with SCORE/ARENA provenance), wins/losses/ties and Pareto membership.
The scatter plot omits unknown dimensions instead of plotting them at zero. The
case heatmap is loaded on demand, retrieves all result pages, and distinguishes
missing evidence from errors and scored zeroes. Tool confusion includes missing
and extra calls; its grid is bounded to 30 rows/columns with all nonzero counts
available below it.

Use **Compare run** on a completed run to choose another completed run from the
same suite or its configured baseline. The comparison shows metric/case deltas,
paired significance and the backend gate verdict/checks. Missing policies are
explicitly identified; they do not imply a passing verdict.

```bash
WEB_SMOKE_WRITE=1 pnpm test:live:experiments
```

This opt-in local smoke seeds a synthetic suite and policy via the API, creates an
experiment through the UI, checks two completed variants, loads the heatmap, sets
a baseline and checks the comparison/gate on desktop and mobile. It preserves the
data and prints the experiment/comparison URLs; screenshots go to
`/tmp/evalscore-w3-*`. Arena success/failure, known-cost plots and tool confusion
are additionally exercised with deterministic browser fixtures.

Nginx permits inline styles for CodeMirror and Recharts runtime rendering; scripts
remain restricted to the same origin by the Content Security Policy.

## Prompts and optimization (W4)

The LOCAL registry creates immutable versions with roles, template text, variables,
notes and provenance. Version history is paginated; selecting a version displays
its content, compares roles/text against its predecessor and initializes the new
version editor. Saving never modifies an existing version. The LiteLLM registry
is read only and reports provider availability and templates the provider hides.

The optimization workspace checks a source run is COMPLETED with a LOCAL snapshot.
Choose source metrics (empty selection uses all), iterations, maximum candidates
and seed. Jobs have paginated history, progress and errors. Select a candidate to
inspect its diff against the original baseline. **Create experiment evaluates the
baseline and all candidates**, regardless of the candidate selected for inspection;
this follows the 0.9.0 API. The resulting experiment links to the W3 leaderboard.
Unchanged candidates are labelled explicitly and do not imply an improvement.

```bash
WEB_SMOKE_WRITE=1 pnpm test:live:prompts
```

Requires the local Compose demo and web services. This opt-in smoke creates a
prompt and version through the UI, checks the remote catalog, seeds a suite with
three deliberate quality failures, starts real GEPA through the UI, inspects the
candidate diff and creates an experiment. It verifies all variants complete
without technical errors and checks mobile layout. Data is retained; URLs are
printed and screenshots saved under `/tmp/evalscore-w4-*`. The default timeout is
15 minutes per asynchronous job (`WEB_SMOKE_TIMEOUT_MS`); model/profile overrides
match the W3 smoke, with `DEMO_MODEL` selecting the local judge model.
CI uses deterministic fixtures, including remote template detail, failed jobs,
invalid source runs, double submissions, version pagination and draft retention.

## Human annotations and calibration (W5)

Open a completed run, inspect a result and select **Annotate metric**. A human pass/fail
label and a score in [0, 1] are independently optional; at least one is required.
Saving replaces the whole annotation, including cleared fields. Deletion requires
confirmation. Judge results remain unchanged. Annotations on errored metrics are
allowed but excluded from calibration because there is no judge score.

**Run calibration** uses the run's current annotations. **Evaluation calibration**
uses annotated completed runs with exactly the current scorecard, listing contributing
and excluded runs. Both show agreement, Cohen kappa, Spearman correlation, counts,
the confusion matrix (human reference, judge prediction) and an advisory threshold.
Score-only annotations contribute to correlation, not label agreement. Unavailable
statistics remain `—`; zero is displayed as zero. Threshold suggestions never
change the scorecard or historical results automatically.

```bash
WEB_SMOKE_WRITE=1 pnpm test:live:reliability
```

This opt-in smoke creates its own suite and completed run using the local demo
target. It saves and reloads a synthetic annotation through the UI, replaces it
with a score-only assessment, checks run/evaluation calibration, changes the
synthetic suite's scorecard to verify exclusion, then deletes the annotation.
It checks mobile layout, prints URLs and saves `/tmp/evalscore-w5-*` screenshots.
Annotations are explicitly synthetic and must not be interpreted as independent
human evidence. CI uses fixtures for invalid/failed saves, missing annotations,
judge errors, active runs, null statistics, zero agreement and incompatible runs.

## Imported traces and offline evaluation (W6)

**Imported traces** browses stored snapshots with server-side trace/session filters
and pagination. Detail pages expose final output, the execution waterfall and the
complete stored snapshot. The external trace identifier and immutable snapshot UUID
are distinct; case bindings always use the snapshot UUID.

Import JSON accepts a normalized trace object or an array of StandardLoggingPayload
events, validated against the generated contract (up to 100 events and 5 MiB).
Equivalent retries reuse stored evidence. Importing does not invoke models.

Select up to 100 snapshots across pages/filters, choose an evaluation, and bind
each snapshot to a different existing case using the paginated case picker. Review
the bindings and scorecard before scheduling. Trace runs use one attempt per case,
pin the evidence and scorecard, and do not invoke the target. Judge-based metrics
may still call their configured judge. Missing final text and recorded execution
errors produce ERROR results, not quality failures. Run pages identify IMPORTED
execution and link back to each source snapshot.

```bash
WEB_SMOKE_WRITE=1 pnpm test:live:traces
```

The opt-in local demo imports synthetic success/failure events through the UI,
checks retry/normalized deduplication, filters and binds both snapshots, then
evaluates them against an intentionally unavailable HTTP target using EXACT_MATCH.
It verifies PASSED/ERROR results, source provenance and that the suite repetitions
remain unchanged. No model calls are needed for this smoke. Data is retained;
URLs are printed and screenshots saved under `/tmp/evalscore-w6-*`.
