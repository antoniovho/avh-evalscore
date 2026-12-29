# Evalscore web

The frontend lives beside the backend in this repository. W1 and W2 provide a
responsive workspace, light/dark theme, evaluation and scorecard authoring,
single-turn/multi-turn/trajectory cases, JSONL import/export, execution and
cancellation, result filtering, complete traces and decision evidence. Run history
includes pass-rate trends and baseline management. Counts come from the API; no
demo data is bundled into the application. See [the plan](../docs/plan.md) for W3–W6.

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

This creates persistent synthetic suites/cases/runs, invokes `local-gateway` /
`local-model`, round-trips JSONL, sets/clears the baseline and checks desktop/mobile
evidence. It prints the created URLs and saves screenshots under `/tmp/evalscore-w2-*`.
Override `WEB_SMOKE_ORIGIN`, `WEB_SMOKE_PROFILE` and `WEB_SMOKE_MODEL` for a different
local setup. Normal CI browser tests use fixtures and do not invoke models.

Nginx permits inline styles for CodeMirror and Recharts runtime rendering; scripts
remain restricted to the same origin by the Content Security Policy.
