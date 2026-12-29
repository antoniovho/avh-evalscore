# Evalscore web

Frontend W1 lives beside the backend in this repository. It provides a responsive
workspace, light/dark theme, a read-only evaluation list with server pagination,
and a searchable metric catalog. Counts come from the API; no demo data is bundled
into the application. Authoring, execution, results and the remaining workspaces
belong to W2–W6 in [the plan](../docs/plan.md).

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
The backend integration suite stays in `code/`; these tests do not call paid models.
An actual OIDC deployment still needs its issuer/client configuration validated
against that environment.

The `Verify web frontend` workflow also builds the unprivileged Nginx image and
validates both Compose profiles. Generated files are excluded from formatting;
application code remains linted and type-checked.
