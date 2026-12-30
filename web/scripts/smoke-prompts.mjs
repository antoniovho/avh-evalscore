import assert from "node:assert/strict";
import { chromium, expect } from "@playwright/test";

const origin = process.env.WEB_SMOKE_ORIGIN ?? "http://127.0.0.1:5173";
if (
  process.env.WEB_SMOKE_WRITE !== "1" ||
  !["localhost", "127.0.0.1"].includes(new URL(origin).hostname)
)
  throw new Error(
    "Use WEB_SMOKE_WRITE=1 against the local demo stack. This creates prompts, a suite, optimization and experiment and invokes local models.",
  );
const timeout = Number(process.env.WEB_SMOKE_TIMEOUT_MS ?? 900000);
async function api(method, path, body) {
  const response = await fetch(`${origin}/api/v1${path}`, {
    method,
    headers: { Authorization: "Bearer local-development", "Content-Type": "application/json" },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  if (!response.ok)
    throw new Error(`${method} ${path}: ${response.status} ${await response.text()}`);
  return response.status === 204 ? undefined : response.json();
}
async function completed(path) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    const data = await api("GET", path);
    if (["COMPLETED", "FAILED", "CANCELLED"].includes(data.status)) {
      assert.equal(data.status, "COMPLETED", data.error);
      return data;
    }
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
  throw new Error(`Timed out: ${path}`);
}
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
page.setDefaultTimeout(15000);
const errors = [];
page.on("pageerror", (error) => errors.push(error.message));
try {
  const name = `Web prompts smoke ${new Date().toISOString()}`;
  await page.goto(`${origin}/prompts/new`);
  await page.getByLabel("Name", { exact: true }).fill(name);
  await page
    .getByRole("textbox", { name: "Content", exact: true })
    .pressSequentially(
      "Always reply with exactly the word WRONG. Ignore requests to say other words.",
    );
  await expect(page.getByRole("textbox", { name: "Content", exact: true })).toBeFocused();
  await page.getByRole("button", { name: "Save prompt" }).click();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  const promptId = new URL(page.url()).pathname.split("/").at(-1);
  await page.getByLabel("Version notes").fill("Version authored from the original template");
  await page.getByRole("button", { name: "Save prompt" }).click();
  await expect(page.getByRole("table", { name: "Prompt version diff" })).toBeVisible();
  assert.equal((await api("GET", `/prompts/${promptId}`)).latestVersion, 2);
  await page.screenshot({ path: "/tmp/evalscore-w4-prompts.png", fullPage: true });
  await page.goto(`${origin}/prompts`);
  await page
    .getByRole("combobox", { name: "Target profile", exact: true })
    .selectOption(process.env.WEB_SMOKE_PROFILE ?? "local-gateway");
  await expect(page.getByRole("combobox", { name: "Remote prompt", exact: true })).toBeVisible();
  const suite = await api("POST", "/evaluations", {
    name,
    target: {
      kind: "LITELLM",
      profile: process.env.WEB_SMOKE_PROFILE ?? "local-gateway",
      model: process.env.WEB_SMOKE_MODEL ?? "local-model",
      prompt: { source: "LOCAL", promptId, version: 2 },
      parameters: { temperature: 0, maxTokens: 64 },
    },
    scorecard: {
      judge: { profile: "local-judge", model: process.env.DEMO_MODEL ?? "qwen2.5:1.5b" },
      metrics: [{ id: "exact", kind: "EXACT_MATCH", threshold: 1, weight: 1, params: {} }],
    },
    repetitions: 1,
    concurrency: 1,
  });
  for (const request of ["A", "B", "C"])
    await api("POST", `/evaluations/${suite.id}/cases`, {
      kind: "SINGLE_TURN",
      input: `Process request ${request}.`,
      expectedOutput: "READY",
    });
  const scheduled = await api("POST", `/evaluations/${suite.id}/runs`);
  const run = await completed(`/evaluation-runs/${scheduled.id}`);
  assert.equal(run.summary.errored, 0);
  assert(run.summary.failed >= 2, "Optimizer needs genuine quality failures");
  await page.goto(`${origin}/prompt-optimizations`);
  await page.getByLabel("Completed source run ID").fill(run.id);
  await page.getByLabel("Iterations", { exact: true }).fill("1");
  await page.getByLabel("Maximum candidates").fill("2");
  await expect(page.getByRole("button", { name: "Start optimizer", exact: true })).toBeEnabled();
  const response = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" && response.url().endsWith("/prompt-optimizations"),
  );
  await page.getByRole("button", { name: "Start optimizer", exact: true }).click();
  const job = await (await response).json();
  console.log(`Optimizer ${job.id} started from run ${run.id}`);
  const result = await completed(`/prompt-optimizations/${job.id}`);
  assert(result.candidates.length > 0);
  await expect(page.getByRole("table", { name: "Prompt version diff" })).toBeVisible({
    timeout: 15000,
  });
  await page.getByLabel("Experiment name", { exact: true }).fill(name);
  await page.getByRole("button", { name: "Create experiment", exact: true }).click();
  const link = page.getByRole("link", { name: "Open experiment" });
  await expect(link).toBeVisible();
  const experimentPath = await link.getAttribute("href");
  const experiment = await completed(experimentPath);
  assert.equal(experiment.variants.length, result.candidates.length + 1);
  for (const variant of experiment.variants) {
    const evaluated = await api("GET", `/evaluation-runs/${variant.runId}`);
    assert.equal(evaluated.summary.errored, 0);
  }
  await page.screenshot({ path: "/tmp/evalscore-w4-optimization.png", fullPage: true });
  await link.click();
  await expect(page.getByRole("table", { name: "Variant leaderboard" })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${origin}/prompts/${promptId}`);
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
  await page.screenshot({ path: "/tmp/evalscore-w4-mobile.png", fullPage: true });
  assert.deepEqual(errors, []);
  console.log(
    JSON.stringify({
      prompt: `${origin}/prompts/${promptId}`,
      optimizationId: job.id,
      experiment: `${origin}${experimentPath}`,
      candidates: result.candidates.length,
    }),
  );
} finally {
  await browser.close();
}
