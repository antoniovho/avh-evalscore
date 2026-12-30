# Evalscore user guide

Evalscore connects evaluation definitions, execution evidence, comparisons and
human review. The web workspace and backend live in this repository; both use
OpenAPI contract 0.9.0. This guide describes implemented W1–W6 functionality.

## Start the workspace

From the repository root, with Docker Compose available:

```bash
make web
```

Open <http://localhost:5173>. This starts PostgreSQL, migrations, the API and web
workspace; it does not invoke models. API documentation is at
<http://localhost:8080/docs>. For the local model demo:

```bash
make demo
make seed
```

The first demo startup downloads an Ollama model. Seeding runs evaluations,
judges and optimization and can take several minutes on a CPU. It retains
synthetic data. Use `make ps`, `make logs` and `make down` to inspect or stop the
stack. `make clean` additionally deletes database and model volumes.

Local Compose uses mock authentication and development credentials. For deployment,
configure OIDC in the [web runtime configuration](../web/README.md#runtime-configuration-and-authentication)
and matching token validation on the backend. Provider keys stay on the backend.

## Author and execute an evaluation

1. Open **Evaluations**, create a suite and choose its target profile/model.
2. Configure the scorecard: metric IDs, thresholds, weights and, where required,
   a judge profile/model. The metric catalog explains each metric's requirements.
3. Add single-turn, multi-turn or trajectory cases. JSONL import/export is available
   for datasets. A case's expected answer is a reference, not a generated answer.
4. Run the evaluation and inspect progress. Active runs can be cancelled.
5. Inspect result attempts, metric decisions, target/judge traces, costs and errors.

Runs retain their evaluation and resolved prompt snapshots. The expected output
shown in the result drawer is explicitly the **current case definition**; that
lookup does not expose a historical case snapshot. A scored failure and an
execution `ERROR` mean different things. Missing scores/costs remain unknown.

Completed runs expose pass@k and pass^k. Choose k no greater than the available
attempt count per case. These statistics summarize the captured attempts; they
do not create additional executions.

## Compare changes

Use **Experiments** to select a suite and define named variants with different
models, prompt references or parameters. Choose a baseline, repetitions and
optional arena judging, then review the workload before starting.

The leaderboard presents confidence intervals, reliability, Pareto trade-offs
and Elo with its SCORE/ARENA provenance. Load the case heatmap on demand and
inspect tool confusion. Unknown cost/latency dimensions are omitted from the
chart, not drawn as zero. Arena failures remain visible even if variant runs
have usable results.

From a completed run, **Compare run** compares it with another completed run in
the same evaluation or with the configured baseline. Inspect metric/case deltas,
regressions and policy-gate checks. A missing policy is not a passing verdict.
Baseline management is available in the workspace; policy configuration and CI
automation are documented in the [backend guide](../code/README.md) and
[gate action example](examples/evalscore-gate.yml).

## Manage and optimize prompts

**Prompts** creates LOCAL message templates and immutable versions. Variables use
`{{name}}` syntax (letters/underscore followed by letters, digits or underscores).
Select a version to inspect it, compare roles/content with the previous version,
and initialize a new version. Saving does not alter an old version. LiteLLM
registry browsing is read only; some providers do not expose raw templates.

**Optimizations** starts from a COMPLETED run with a LOCAL prompt snapshot.
Choose metrics, iterations, candidate count and seed. The backend additionally
requires a configured judge and at least two distinct cases with failed selected
metrics. Inspect job progress/errors and candidate differences. An unchanged
candidate is valid output and does not imply an improvement.

**Create experiment** evaluates the original baseline and **all** candidates on
the original full dataset/scorecard, independently of the candidate selected for
inspection. It creates a new experiment; no candidate is automatically promoted.
Use separate held-out evidence to assess generalization.

## Annotate and calibrate

On a COMPLETED run, inspect a result and select **Annotate metric**. Supply an
explicit pass/fail label, a score in [0, 1], or both. They are independent: a
score does not imply a label. Save replaces the current annotation, including
cleared fields; delete requires confirmation. Judge results are unchanged.

**Run calibration** uses current annotations for that run. **Evaluation calibration**
uses annotated completed runs with exactly the current scorecard, listing excluded
historical runs. Read human-reference/judge-prediction confusion counts, agreement,
Cohen kappa and Spearman correlation. Score-only annotations contribute only to
correlation. Judge errors are excluded; absent statistics are not zeroes.

Suggested thresholds are advisory. They never update a scorecard, gate policy or
historical result automatically. Demo annotations are synthetic workflow checks,
not independent human evidence.

## Evaluate imported traces

**Imported traces** filters by external trace/session ID and shows immutable
snapshots. Import a normalized JSON object or a StandardLoggingPayload array
(up to 100 events and 5 MiB). Equivalent retries deduplicate; changed evidence
creates a different snapshot. Detail shows stored output, execution steps and JSON.

Select snapshots across pages, choose a suite, and bind each to a distinct existing
case. Review the exact snapshot UUIDs, case UUIDs and scorecard before scheduling.
External trace IDs are labels; bindings use stored snapshot UUIDs.

An IMPORTED run pins the evidence and scorecard with one attempt per case. It does
not invoke the target or change the suite's repetitions. Judge-based metrics may
still invoke their judge. Failed execution evidence or absent final text produces
`ERROR`, distinct from a quality failure. Run bindings link to the original snapshots.
See [trace ingestion](trace-import.md) for callback authentication and batch semantics.

## Verify and reproduce demos

Use the versions in [`.tool-versions`](../.tool-versions). From `web/`:

```bash
pnpm install --frozen-lockfile
pnpm verify
pnpm test:e2e
```

`verify` runs lint, unit tests, TypeScript and the production build. Playwright
uses that build, so run it after a successful build. Browser fixtures do not call
providers. The opt-in commands below write synthetic data to the local stack:

| Command from `web/` | Validates | Model calls |
| --- | --- | --- |
| `WEB_SMOKE_WRITE=1 pnpm test:live` | Suites, cases, runs, evidence, baseline | Yes |
| `WEB_SMOKE_WRITE=1 pnpm test:live:experiments` | Experiments, leaderboard, heatmap, comparisons | Yes |
| `WEB_SMOKE_WRITE=1 pnpm test:live:prompts` | Versions, GEPA, candidate experiment | Yes |
| `WEB_SMOKE_WRITE=1 pnpm test:live:reliability` | Annotations, replacement, calibration, exclusion/deletion | Yes, to create the source run |
| `WEB_SMOKE_WRITE=1 pnpm test:live:traces` | Import/deduplication and offline replay | No, uses EXACT_MATCH |

These commands retain their data, print URLs and save screenshots under `/tmp`.
Backend unit/PostgreSQL integration commands are in [code/README.md](../code/README.md).
Root `make verify` checks only the backend.

## Contract updates and releases

The contract, backend package and frontend package have independent versions.
Frontend-only work that reuses the 0.9.0 API does not require a contract release.
For API changes, review the contract and implementation together. A local bundled
contract can generate code before publication; do not hand-edit generated files.
After the contract is released, update its version/checksum and regenerate the
backend and web clients using their README instructions, then validate consumers.

Merge stacked frontend PRs in dependency order W1 → W2 → W3 → W4 → W5 → W6 → docs.
Publish a backend release when a reviewed backend state needs a distributable tag;
it is not required merely to review or run a frontend branch. Release workflows
and version metadata must be checked before publishing. This documentation does
not merge branches or publish a release.
