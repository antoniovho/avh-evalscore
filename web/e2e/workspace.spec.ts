import { expect, type Page, test } from "@playwright/test";

async function mockApi(page: Page, token = "local-development") {
  await page.route("**/api/v1/**", async (route) => {
    expect(route.request().headers().authorization).toBe(`Bearer ${token}`);
    const url = new URL(route.request().url());
    if (url.pathname.endsWith("/evaluations")) {
      const offset = Number(url.searchParams.get("offset"));
      const limit = Number(url.searchParams.get("limit"));
      await route.fulfill({
        json: {
          data: Array.from({ length: Math.min(limit, 12 - offset) }, (_, index) => ({
            id: `suite-${offset + index}`,
            name: `Support quality ${offset + index + 1}`,
            description: "Support conversations evaluated for quality and safety",
            target: { kind: "LITELLM", profile: "local", model: "test-model" },
            scorecard: { metrics: [{ id: "relevancy", kind: "ANSWER_RELEVANCY" }] },
            repetitions: 1,
            concurrency: 1,
            createdAt: "2026-12-01T10:00:00Z",
            updatedAt: "2026-12-28T10:00:00Z",
          })),
          pagination: { offset, limit, total: 12 },
        },
      });
    } else if (url.pathname.endsWith("/metrics")) {
      await route.fulfill({
        json: {
          data: [
            {
              kind: "ANSWER_RELEVANCY",
              name: "Answer relevancy",
              family: "QUALITY",
              description: "Measure how well an answer addresses the input.",
              requiresJudge: true,
              parameters: [],
              caseRequirements: [
                { caseKind: "SINGLE_TURN", requiredFields: ["input", "actualOutput"] },
              ],
            },
            {
              kind: "TOXICITY",
              name: "Toxicity",
              family: "SAFETY",
              description: "Identify harmful language in generated answers.",
              requiresJudge: true,
              parameters: [],
              caseRequirements: [{ caseKind: "SINGLE_TURN", requiredFields: ["actualOutput"] }],
            },
          ],
        },
      });
    } else {
      await route.fulfill({ json: { data: [{ name: "Local profile", provider: "OLLAMA" }] } });
    }
  });
}

test.beforeEach(async ({ page }) => mockApi(page));

test("overview shows API-backed data and theme persists across reload", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Evaluation overview" })).toBeVisible();
  await expect(page.getByText("Support quality 1", { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Workspace statistics" })).toContainText("12");
  await page.getByRole("button", { name: "Switch to dark theme" }).click();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.getByRole("button", { name: "Switch to light theme" })).toBeVisible();
});

test("evaluation pagination and direct routes survive reload", async ({ page }) => {
  await page.goto("/evaluations");
  await expect(page.getByText("Support quality 1", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Previous" })).toBeDisabled();
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(page.getByText("Support quality 11", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Next", exact: true })).toBeDisabled();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Evaluations", exact: true })).toBeVisible();
});

test("catalog can be searched and its empty state is explicit", async ({ page }) => {
  await page.goto("/metrics");
  await expect(page.getByRole("heading", { name: "Answer relevancy" })).toBeVisible();
  await page.getByRole("searchbox").fill("toxicity");
  await expect(page.getByRole("heading", { name: "Answer relevancy" })).not.toBeVisible();
  await expect(page.getByRole("heading", { name: "Toxicity" })).toBeVisible();
  await page.getByRole("searchbox").fill("nonexistent");
  await expect(page.getByText("No metrics match your search.")).toBeVisible();
});

test("failed API request can be retried and empty evaluations are handled", async ({ page }) => {
  let failing = true;
  await page.route("**/api/v1/evaluations?*", (route) =>
    route.fulfill(
      failing
        ? { status: 503, json: {} }
        : { json: { data: [], pagination: { offset: 0, limit: 10, total: 0 } } },
    ),
  );
  await page.goto("/evaluations");
  await expect(page.getByRole("alert")).toBeVisible();
  failing = false;
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByText("No evaluations yet")).toBeVisible();
});

test("invalid runtime configuration prevents API calls", async ({ page }) => {
  let apiCalls = 0;
  page.on("request", (request) => {
    if (request.url().includes("/api/v1/")) apiCalls++;
  });
  await page.route("**/config.json", (route) =>
    route.fulfill({ json: { apiBaseUrl: "//untrusted-host", auth: { mode: "development" } } }),
  );
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText("Workspace unavailable");
  expect(apiCalls).toBe(0);
});

test("OIDC mode waits for sign-in before querying API", async ({ page }) => {
  let apiCalls = 0;
  page.on("request", (request) => {
    if (request.url().includes("/api/v1/")) apiCalls++;
  });
  await page.route("**/config.json", (route) =>
    route.fulfill({
      json: {
        apiBaseUrl: "/api",
        auth: {
          mode: "oidc",
          authority: "https://identity.example.org",
          clientId: "evalscore-web",
        },
      },
    }),
  );
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeVisible();
  expect(apiCalls).toBe(0);
});

test("navigation works on desktop and mobile", async ({ page }, testInfo) => {
  await page.goto("/");
  if (testInfo.project.name === "mobile")
    await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("navigation").getByRole("link", { name: "Metric catalog" }).click();
  await expect(page.getByRole("heading", { name: "Metric catalog" })).toBeVisible();
});

test("an OIDC session supplies its token and local sign-out removes protected content", async ({
  page,
}) => {
  await mockApi(page, "oidc-test-token");
  await page.route("**/config.json", (route) =>
    route.fulfill({
      json: {
        apiBaseUrl: "/api",
        auth: {
          mode: "oidc",
          authority: "https://identity.example.org",
          clientId: "evalscore-web",
        },
      },
    }),
  );
  await page.addInitScript(() => {
    sessionStorage.setItem(
      "oidc.user:https://identity.example.org:evalscore-web",
      JSON.stringify({
        access_token: "oidc-test-token",
        token_type: "Bearer",
        scope: "openid profile",
        expires_at: Math.floor(Date.now() / 1000) + 3600,
        profile: { sub: "test-user", iss: "https://identity.example.org", aud: "evalscore-web" },
      }),
    );
  });
  await page.goto("/");
  await expect(page.getByText("Support quality 1", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Sign out locally" }).click();
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeVisible();
  await expect(page.getByText("Support quality 1", { exact: true })).not.toBeVisible();
  expect(
    await page.evaluate(() =>
      sessionStorage.getItem("oidc.user:https://identity.example.org:evalscore-web"),
    ),
  ).toBeNull();
});
