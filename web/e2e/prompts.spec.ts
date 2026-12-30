import { expect, type Page, test } from "@playwright/test";
import type {
  CreatePromptRequest,
  PromptOptimization,
  PromptVersion,
} from "../src/api/generated/models";

const id = "11111111-1111-4111-8111-111111111111";
const runId = "22222222-2222-4222-8222-222222222222";
const now = "2026-12-30T12:00:00Z";
const prompt = { id, name: "Support", latestVersion: 12, createdAt: now, updatedAt: now };
const version = (number: number): PromptVersion => ({
  promptId: id,
  version: number,
  messages: [{ role: number === 1 ? "system" : "user", content: "Hello {{name}}" }],
  variables: ["name"],
  origin: "MANUAL",
  contentSha256: "a".repeat(64),
  createdAt: now,
});
const job: PromptOptimization = {
  id,
  evaluationId: id,
  sourceRunId: runId,
  status: "COMPLETED",
  algorithm: "GEPA",
  metricIds: ["exact"],
  trainingCaseIds: [id],
  basePromptRef: { source: "LOCAL", promptId: id, version: 1 },
  iterations: 3,
  maxCandidates: 3,
  randomSeed: 42,
  candidates: [{ promptRef: { source: "LOCAL", promptId: id, version: 2 }, changedFromBase: true }],
  createdAt: now,
  updatedAt: now,
};

async function workspace(
  page: Page,
  options: { ineligible?: boolean; failed?: boolean; rejectSave?: boolean } = {},
) {
  const writes: { path: string; body: Record<string, unknown> }[] = [];
  let latest = 12;
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname.replace("/api/v1", "");
    const offset = Number(url.searchParams.get("offset") ?? 0);
    const json = (value: unknown, status = 200) => route.fulfill({ json: value, status });
    const list = (data: unknown[], total = data.length) => ({
      data,
      pagination: { offset, limit: 10, total },
    });
    if (request.method() === "POST") {
      writes.push({ path, body: request.postDataJSON() });
      await new Promise((resolve) => setTimeout(resolve, 200));
      if (options.rejectSave) return json({ detail: "Save rejected" }, 422);
      if (path === "/prompts") return json({ ...prompt, latestVersion: 1 }, 201);
      if (path.endsWith("/versions"))
        return json({ ...version(++latest), ...request.postDataJSON() }, 201);
      if (path === "/prompt-optimizations") return json(job, 202);
      if (path.endsWith("/experiments")) return json({ id: runId }, 202);
    }
    if (path === "/prompts") return json(list([prompt]));
    if (path === `/prompts/${id}`) return json({ ...prompt, latestVersion: latest });
    if (path === `/prompts/${id}/versions`)
      return json(
        list(
          Array.from({ length: Math.min(10, latest - offset) }, (_, index) =>
            version(offset + index + 1),
          ),
          latest,
        ),
      );
    if (path.startsWith(`/prompts/${id}/versions/`))
      return json(version(Number(path.split("/").at(-1))));
    if (path === "/catalog/target-profiles")
      return json({ data: [{ kind: "LITELLM", name: "local", modelSelection: true }] });
    if (path.endsWith("/local/prompts"))
      return json({
        profile: "local",
        status: "AVAILABLE",
        prompts: [{ id: "support", version: 2 }],
      });
    if (path.endsWith("/local/prompts/support"))
      return json({
        profile: "local",
        id: "support",
        version: 2,
        template: "Remote support template",
      });
    if (path === `/evaluation-runs/${runId}`)
      return json({
        id: runId,
        status: options.ineligible ? "RUNNING" : "COMPLETED",
        promptSnapshot: { source: "LOCAL" },
        snapshot: { scorecard: { metrics: [{ id: "exact" }] } },
      });
    if (path === "/prompt-optimizations")
      return json(list([{ ...job, id: offset ? runId : id }], 11));
    if (path.startsWith("/prompt-optimizations/"))
      return json(
        options.failed
          ? { ...job, status: "FAILED", candidates: [], error: "Provider unavailable" }
          : job,
      );
    return json({ detail: `Unexpected ${path}` }, 404);
  });
  return writes;
}

test("prompt editing retains focus, duplicate messages and saves once", async ({ page }) => {
  const writes = await workspace(page);
  await page.goto("/prompts/new");
  await page.getByLabel("Name", { exact: true }).fill("Support");
  await page
    .getByRole("textbox", { name: "Content", exact: true })
    .pressSequentially("Hello {{name}}");
  await expect(page.getByRole("textbox", { name: "Content", exact: true })).toBeFocused();
  await expect(page.getByRole("textbox", { name: "Content", exact: true })).toHaveValue(
    "Hello {{name}}",
  );
  await page.getByRole("button", { name: "Add message" }).click();
  await page.getByRole("textbox", { name: "Content", exact: true }).nth(1).fill("Hello {{name}}");
  await page.getByRole("combobox", { name: "Role", exact: true }).nth(1).selectOption("system");
  await page.getByRole("button", { name: "Save prompt" }).evaluate((button) => {
    (button as HTMLButtonElement).click();
    (button as HTMLButtonElement).click();
  });
  await expect(page).toHaveURL(new RegExp(`/prompts/${id}$`));
  expect(writes).toHaveLength(1);
  expect((writes[0].body as unknown as CreatePromptRequest).messages).toEqual([
    { role: "system", content: "Hello {{name}}" },
    { role: "system", content: "Hello {{name}}" },
  ]);
});

test("version one, role diff, paginated history and initialized new versions", async ({ page }) => {
  const writes = await workspace(page);
  await page.goto(`/prompts/${id}`);
  await expect(page.getByRole("heading", { name: "Version 1", exact: true })).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Content", exact: true })).toHaveValue(
    "Hello {{name}}",
  );
  await page.getByRole("button", { name: "v2 · MANUAL", exact: true }).click();
  const diff = page.getByRole("table", { name: "Prompt version diff" });
  await expect(diff).toContainText("system");
  await expect(diff).toContainText("user");
  await expect(diff).toContainText("Changed");
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await page.getByRole("button", { name: "v12 · MANUAL", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Version 12", exact: true })).toBeVisible();
  await page.getByRole("textbox", { name: "Content", exact: true }).fill("Updated template");
  await page.getByRole("button", { name: "Save prompt" }).click();
  await expect(page.getByRole("heading", { name: "Version 13", exact: true })).toBeVisible();
  expect(writes[0].path).toBe(`/prompts/${id}/versions`);
});

test("LiteLLM registry is read only", async ({ page }) => {
  const writes = await workspace(page);
  await page.goto("/prompts");
  await page.getByRole("combobox", { name: "Target profile", exact: true }).selectOption("local");
  await page.getByRole("combobox", { name: "Remote prompt", exact: true }).selectOption("support");
  await expect(page.getByText("Remote support template")).toBeVisible();
  expect(writes).toHaveLength(0);
});

test("optimization creates once, inspects candidates and creates an experiment", async ({
  page,
}) => {
  const writes = await workspace(page);
  await page.goto("/prompt-optimizations");
  await page.getByLabel("Completed source run ID").fill(runId);
  const start = page.getByRole("button", { name: "Start optimizer", exact: true });
  await expect(start).toBeEnabled();
  await start.evaluate((button) => {
    (button as HTMLButtonElement).click();
    (button as HTMLButtonElement).click();
  });
  await expect(page.getByRole("table", { name: "Prompt version diff" })).toBeVisible();
  expect(writes).toHaveLength(1);
  expect(writes[0].body).toEqual({
    sourceRunId: runId,
    iterations: 3,
    maxCandidates: 3,
    randomSeed: 42,
  });
  await page.getByLabel("Experiment name", { exact: true }).fill("Candidate comparison");
  await page.getByRole("button", { name: "Create experiment", exact: true }).evaluate((button) => {
    (button as HTMLButtonElement).click();
    (button as HTMLButtonElement).click();
  });
  await expect(page.getByRole("link", { name: "Open experiment" })).toHaveAttribute(
    "href",
    `/experiments/${runId}`,
  );
  expect(writes).toHaveLength(2);
  expect(writes[1].body).toEqual({ name: "Candidate comparison", repetitions: 1 });
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(page.getByRole("button", { name: "Inspect 22222222" })).toBeVisible();
});

test("invalid sources cannot start and failed jobs remain inspectable", async ({ page }) => {
  const writes = await workspace(page, { ineligible: true, failed: true });
  await page.goto("/prompt-optimizations");
  await page.getByLabel("Completed source run ID").fill(runId);
  await expect(page.getByRole("alert")).toContainText("must be COMPLETED");
  await expect(page.getByRole("button", { name: "Start optimizer" })).toBeDisabled();
  await page.getByRole("button", { name: "Inspect 11111111" }).click();
  await expect(page.getByText("Provider unavailable")).toBeVisible();
  await expect(page.getByRole("button", { name: "Create experiment" })).toHaveCount(0);
  expect(writes).toHaveLength(0);
});

test("save errors preserve the draft and allow retry", async ({ page }) => {
  const writes = await workspace(page, { rejectSave: true });
  await page.goto("/prompts/new");
  await page.getByLabel("Name", { exact: true }).fill("Support");
  await page.getByRole("textbox", { name: "Content", exact: true }).fill("Keep this draft");
  await page.getByRole("button", { name: "Save prompt" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Content", exact: true })).toHaveValue(
    "Keep this draft",
  );
  await expect(page.getByRole("button", { name: "Save prompt" })).toBeEnabled();
  expect(writes).toHaveLength(1);
});
