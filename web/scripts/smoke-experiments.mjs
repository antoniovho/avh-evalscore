import assert from "node:assert/strict";
import { chromium, expect } from "@playwright/test";

const origin = process.env.WEB_SMOKE_ORIGIN ?? "http://127.0.0.1:5173";
if (
  process.env.WEB_SMOKE_WRITE !== "1" ||
  !["localhost", "127.0.0.1"].includes(new URL(origin).hostname)
)
  throw new Error(
    "Use WEB_SMOKE_WRITE=1 against the local demo stack. This creates a persistent suite and experiment.",
  );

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
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
page.setDefaultTimeout(15000);
const errors = [];
page.on("pageerror", (error) => errors.push(error.message));
page.on("console", (message) => {
  if (message.type() === "error" && !message.text().includes("404")) errors.push(message.text());
});
try {
  const name = `Web experiment smoke ${new Date().toISOString()}`;
  const suite = await api("POST", "/evaluations", {
    name,
    target: {
      kind: "LITELLM",
      profile: process.env.WEB_SMOKE_PROFILE ?? "local-gateway",
      model: process.env.WEB_SMOKE_MODEL ?? "local-model",
      parameters: { temperature: 0, maxTokens: 32 },
    },
    scorecard: {
      metrics: [{ id: "exact", kind: "EXACT_MATCH", threshold: 1, weight: 1, params: {} }],
    },
    repetitions: 1,
    concurrency: 1,
  });
  await api("POST", `/evaluations/${suite.id}/cases`, {
    kind: "SINGLE_TURN",
    input: "Reply exactly Hello.",
    expectedOutput: "Hello",
  });
  await api("PUT", `/evaluations/${suite.id}/gate-policy`, {
    minPassRate: 1,
    maxScoreDrop: 0.1,
    errorPolicy: "FAIL",
  });
  await page.goto(`${origin}/experiments/new`);
  await page.getByLabel("Find evaluation", { exact: true }).fill(name);
  await expect(
    page.getByLabel("Evaluation", { exact: true }).getByRole("option", { name, exact: true }),
  ).toHaveCount(1);
  await page.getByLabel("Evaluation", { exact: true }).selectOption(suite.id);
  await page.getByLabel("Experiment name", { exact: true }).fill(name);
  await page.getByRole("button", { name: "Review experiment" }).click();
  await expect(page.getByRole("region", { name: "Experiment review" })).toContainText(
    "Target attempts: 2",
  );
  await page.getByRole("button", { name: "Create and run experiment" }).click();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  const experimentUrl = page.url();
  await expect(page.getByRole("table", { name: "Variant leaderboard" })).toBeVisible({
    timeout: 180000,
  });
  const experiment = await api("GET", `/experiments/${experimentUrl.split("/").at(-1)}`);
  assert.equal(experiment.status, "COMPLETED");
  const leaderboard = await api("GET", `/experiments/${experiment.id}/leaderboard`);
  assert.equal(leaderboard.entries.length, 2);
  assert(leaderboard.entries.every((entry) => entry.attempts.errored === 0));
  await page.getByRole("button", { name: "Load case heatmap" }).click();
  await expect(page.getByRole("table", { name: "Variant case heatmap" })).toContainText(
    "1 attempts · 0 errors",
  );
  await page.screenshot({ path: "/tmp/evalscore-w3-experiment.png", fullPage: true });
  const baseline = experiment.variants.find((variant) => variant.name === "baseline");
  const candidate = experiment.variants.find((variant) => variant.name === "candidate");
  assert(baseline && candidate);
  await page.goto(`${origin}/runs/${baseline.runId}`);
  await page.getByRole("button", { name: "Set as baseline" }).click();
  await expect(page.getByText("This run is now the evaluation baseline.")).toBeVisible();
  await page.goto(`${origin}/runs/${candidate.runId}`);
  await page.getByRole("link", { name: "Compare run", exact: true }).click();
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByRole("table", { name: "Gate checks" })).toContainText("MIN_PASS_RATE");
  const comparison = await api("GET", `/evaluation-runs/${candidate.runId}/comparison`);
  assert.equal(comparison.baselineRunId, baseline.runId);
  await expect(
    page.getByText(`Verdict: ${comparison.gate.verdict}`, { exact: true }),
  ).toBeVisible();
  await page.screenshot({ path: "/tmp/evalscore-w3-comparison.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
  await page.goto(experimentUrl);
  await expect(page.getByRole("table", { name: "Variant leaderboard" })).toBeVisible();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
  await page.screenshot({ path: "/tmp/evalscore-w3-mobile.png", fullPage: true });
  assert.deepEqual(errors, [], "Browser errors");
  console.log("Experiment:", experimentUrl);
  console.log("Comparison:", `${origin}/runs/${candidate.runId}/compare`);
  console.log("Two completed variants, leaderboard, heatmap, baseline and gate comparison passed.");
} finally {
  await browser.close();
}
