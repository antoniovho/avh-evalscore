import assert from "node:assert/strict";
import { chromium, expect } from "@playwright/test";

const origin = process.env.WEB_SMOKE_ORIGIN ?? "http://127.0.0.1:5173";
if (
  process.env.WEB_SMOKE_WRITE !== "1" ||
  !["localhost", "127.0.0.1"].includes(new URL(origin).hostname)
)
  throw new Error(
    "Use WEB_SMOKE_WRITE=1 against the local demo stack. This creates a suite, run and synthetic human annotations.",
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
try {
  const request = {
    name: `Web reliability smoke ${new Date().toISOString()}`,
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
  };
  const suite = await api("POST", "/evaluations", request);
  for (const word of ["Hello", "Ready"])
    await api("POST", `/evaluations/${suite.id}/cases`, {
      kind: "SINGLE_TURN",
      input: `Reply with exactly ${word}`,
      expectedOutput: word,
    });
  const scheduled = await api("POST", `/evaluations/${suite.id}/runs`);
  const deadline = Date.now() + Number(process.env.WEB_SMOKE_TIMEOUT_MS ?? 180000);
  let run;
  while (Date.now() < deadline) {
    run = await api("GET", `/evaluation-runs/${scheduled.id}`);
    if (["COMPLETED", "FAILED", "CANCELLED"].includes(run.status)) break;
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
  assert.equal(run.status, "COMPLETED");
  assert.equal(run.summary.errored, 0);
  const resultPage = await api("GET", `/evaluation-runs/${run.id}/results?limit=20`);
  const first = resultPage.data[0];
  const annotationPath = `/evaluation-runs/${run.id}/results/${first.id}/annotations/exact`;
  await page.goto(`${origin}/runs/${run.id}`);
  await page.getByRole("button", { name: "Inspect result" }).first().click();
  await page.getByRole("button", { name: "Annotate exact" }).click();
  await page.getByRole("combobox", { name: "Human label" }).selectOption("fail");
  await page.getByLabel("Human score").fill("0");
  await page
    .getByRole("textbox", { name: "Comment" })
    .fill("Synthetic demo annotation, not independent human evidence");
  await page.getByRole("button", { name: "Save annotation" }).click();
  await expect(page.getByRole("status")).toContainText("Saved annotation");
  const saved = await api("GET", annotationPath);
  assert.equal(saved.passed, false);
  assert.equal(saved.score, 0);
  await page.screenshot({ path: "/tmp/evalscore-w5-annotation.png", fullPage: true });
  await page.goto(`${origin}/runs/${run.id}/calibration`);
  await expect(page.getByRole("region", { name: "Calibration exact", exact: true })).toContainText(
    "1 annotations",
  );
  const report = await api("GET", `/evaluation-runs/${run.id}/calibration`);
  assert.equal(report.metrics[0].labeledPairs, 1);
  assert.equal(report.metrics[0].scoredPairs, 1);
  const judgeMetric = first.metricScores.find((metric) => metric.metricId === "exact");
  assert(judgeMetric, "The annotated metric must exist in the persisted result");
  const agreement = judgeMetric.passed ? 0 : 1;
  assert.equal(report.metrics[0].agreement, agreement);
  assert.deepEqual(report.metrics[0].confusion, {
    truePositive: 0,
    falseNegative: 0,
    falsePositive: judgeMetric.passed ? 1 : 0,
    trueNegative: judgeMetric.passed ? 0 : 1,
  });
  await expect(
    page
      .locator(".summary-grid div")
      .filter({ has: page.getByText("Agreement", { exact: true }) })
      .locator("dd"),
  ).toHaveText(`${(agreement * 100).toFixed(1)}%`);
  const aggregate = await api("GET", `/evaluations/${suite.id}/calibration`);
  assert.deepEqual(aggregate.runIds, [run.id]);
  await page.goto(`${origin}/evaluations/${suite.id}/calibration`);
  await expect(page.getByText("1 compatible runs · 0 excluded runs")).toBeVisible();
  await page.screenshot({ path: "/tmp/evalscore-w5-calibration.png", fullPage: true });
  await page.goto(`${origin}/runs/${run.id}`);
  await page.getByRole("button", { name: "Inspect result" }).first().click();
  await page.getByRole("button", { name: "Annotate exact" }).click();
  await expect(page.getByLabel("Human score")).toHaveValue("0");
  await page.getByRole("combobox", { name: "Human label" }).selectOption("");
  await page.getByLabel("Human score").fill("0.5");
  await page.getByRole("button", { name: "Save annotation" }).click();
  await expect(page.getByRole("button", { name: "Delete annotation" })).toBeEnabled();
  await expect.poll(async () => (await api("GET", annotationPath)).passed).toBe(null);
  const scoreOnly = await api("GET", `/evaluation-runs/${run.id}/calibration`);
  assert.equal(scoreOnly.metrics[0].labeledPairs, 0);
  assert.equal(scoreOnly.metrics[0].scoredPairs, 1);
  await api("PATCH", `/evaluations/${suite.id}`, {
    ...request,
    scorecard: { metrics: [{ ...request.scorecard.metrics[0], threshold: 0.5 }] },
  });
  await page.goto(`${origin}/evaluations/${suite.id}/calibration`);
  await expect(page.getByText("0 compatible runs · 1 excluded runs")).toBeVisible();
  await page.getByText("Excluded runs (status or scorecard incompatible)", { exact: true }).click();
  await expect(page.getByRole("link", { name: run.id })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
  await page.screenshot({ path: "/tmp/evalscore-w5-mobile.png", fullPage: true });
  await page.goto(`${origin}/runs/${run.id}`);
  await page.getByRole("button", { name: "Inspect result" }).first().click();
  await page.getByRole("button", { name: "Annotate exact" }).click();
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Delete annotation" }).click();
  await expect(page.getByRole("status")).toContainText("No current annotation");
  assert.equal(
    (await api("GET", `/evaluation-runs/${run.id}/calibration`)).metrics[0].annotations,
    0,
  );
  assert.deepEqual(errors, []);
  console.log(
    JSON.stringify({
      run: `${origin}/runs/${run.id}`,
      calibration: `${origin}/evaluations/${suite.id}/calibration`,
      annotations: "create, replace, score-only and delete verified",
      incompatibleScorecard: "excluded",
    }),
  );
} finally {
  await browser.close();
}
