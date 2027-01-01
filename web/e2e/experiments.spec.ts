import { expect, type Page, test } from "@playwright/test";
import type {
  CreateExperimentRequest,
  Evaluation,
  EvaluationResult,
  Experiment,
  Leaderboard,
  RunComparison,
} from "../src/api/generated/models";

const suiteId = "11111111-1111-4111-8111-111111111111";
const experimentId = "22222222-2222-4222-8222-222222222222";
const baselineId = "33333333-3333-4333-8333-333333333333";
const candidateId = "44444444-4444-4444-8444-444444444444";
const caseId = "55555555-5555-4555-8555-555555555555";
const now = "2026-12-29T12:00:00Z";
const suite: Evaluation = {
  id: suiteId,
  name: "Experiment suite",
  target: {
    kind: "LITELLM",
    profile: "local",
    model: "model",
    prompt: { source: "LOCAL", promptId: suiteId, version: 2 },
    parameters: { temperature: 0 },
  },
  scorecard: {
    metrics: [{ id: "exact", kind: "EXACT_MATCH", threshold: 1, weight: 1, params: {} }],
    judge: { profile: "judge", model: "judge-model" },
  },
  repetitions: 2,
  concurrency: 1,
  createdAt: now,
  updatedAt: now,
};
const attempts = { total: 2, passed: 1, failed: 0, errored: 1 };
const result: EvaluationResult = {
  id: caseId,
  caseId,
  attempt: 1,
  status: "PASSED",
  score: 1,
  passed: true,
  reasoning: "Matched",
  metricScores: [],
  createdAt: now,
};
const significance = {
  scoreDelta: -0.2,
  lower: -0.4,
  upper: -0.1,
  pValue: 0.01,
  significant: true,
  sharedCases: 1,
};
const board: Leaderboard = {
  experimentId,
  evaluationId: suiteId,
  baselineVariant: "baseline",
  k: 2,
  ratingSource: "ARENA",
  confidenceLevel: 0.95,
  bootstrapResamples: 1000,
  entries: [baselineId, candidateId].map((runId, index) => ({
    variant: index ? "candidate" : "baseline",
    runId,
    runStatus: "COMPLETED",
    rank: index + 1,
    attempts,
    passRate: 0.5,
    score: { mean: index ? 0.8 : 1, lower: 0.6, upper: 1 },
    metrics: [
      { metricId: "exact", kind: "EXACT_MATCH", mean: 0.8, lower: 0.6, upper: 1, passRate: 0.5 },
    ],
    passAtK: 1,
    passHatK: 0,
    meanCostUsd: index ? null : 0.01,
    latencyMs: { p50: 100, p95: 150 },
    elo: 1000 + (index ? -50 : 50),
    wins: index ? 0 : 1,
    losses: index ? 1 : 0,
    ties: 0,
    pareto: !index,
    ...(index ? { comparison: significance } : {}),
    toolConfusion: [
      { expected: "search", chosen: "search", count: 2 },
      { expected: "search", chosen: null, count: 1 },
    ],
  })),
};
const comparison: RunComparison = {
  runId: candidateId,
  baselineRunId: baselineId,
  regressions: 1,
  improvements: 0,
  significance,
  summary: {
    baseline: {
      runId: baselineId,
      attempts,
      cases: 1,
      passRate: 0.5,
      meanScore: 1,
      totalCostUsd: 0.02,
    },
    candidate: {
      runId: candidateId,
      attempts,
      cases: 1,
      passRate: 0.5,
      meanScore: 0.8,
      totalCostUsd: null,
    },
    passRateDelta: 0,
    scoreDelta: -0.2,
    costIncrease: null,
  },
  metrics: [
    {
      metricId: "exact",
      kind: "EXACT_MATCH",
      baselineMean: 1,
      candidateMean: 0.8,
      delta: -0.2,
      baselinePassRate: 0.5,
      candidatePassRate: 0.5,
    },
  ],
  cases: [
    {
      caseId,
      baselineScore: 1,
      candidateScore: 0.8,
      delta: -0.2,
      baselinePassRate: 0.5,
      candidatePassRate: 0.5,
      change: "REGRESSION",
    },
  ],
  gate: {
    runId: candidateId,
    baselineRunId: baselineId,
    verdict: "FAIL",
    checks: [
      {
        rule: "MAX_SCORE_DROP",
        status: "FAILED",
        actual: 0.2,
        limit: 0.1,
        detail: "Score drop exceeds policy.",
      },
    ],
  },
};

async function workspace(page: Page, failedArena = false) {
  let submitted: CreateExperimentRequest | undefined;
  let reads = 0;
  let noBaseline = false;
  const experiment = (): Experiment => ({
    id: experimentId,
    name: submitted?.name ?? "Model comparison",
    evaluationId: suiteId,
    variants: [baselineId, candidateId].map((runId, index) => ({
      name: index ? "candidate" : "baseline",
      target: suite.target,
      runId,
      runStatus: reads > 1 ? "COMPLETED" : "RUNNING",
    })),
    baselineVariant: "baseline",
    repetitions: 2,
    status: reads > 1 ? (failedArena ? "FAILED" : "COMPLETED") : "RUNNING",
    arenaStatus: reads > 1 ? (failedArena ? "FAILED" : "COMPLETED") : "PENDING",
    ...(failedArena ? { arenaError: "Judge unavailable" } : {}),
    createdAt: now,
    updatedAt: now,
  });
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const json = (value: unknown, status = 200) => route.fulfill({ json: value, status });
    const list = (data: unknown[]) => ({
      data,
      pagination: { offset: 0, limit: 10, total: data.length },
    });
    if (path === "/api/v1/evaluations") return json(list([suite]));
    if (path === `/api/v1/evaluations/${suiteId}`) return json(suite);
    if (path.endsWith("/cases"))
      return json({ ...list([]), pagination: { total: 1, offset: 0, limit: 1 } });
    if (path.endsWith("/catalog/target-profiles"))
      return json({ data: [{ kind: "LITELLM", name: "local", modelSelection: true }] });
    if (path.endsWith("/models"))
      return json({ status: "AVAILABLE", models: [{ id: "model" }, { id: "model-2" }] });
    if (path === "/api/v1/experiments") {
      if (request.method() === "POST") {
        submitted = request.postDataJSON();
        reads = 0;
        return json(experiment(), 202);
      }
      return json(list([experiment()]));
    }
    if (path === `/api/v1/experiments/${experimentId}`) {
      reads++;
      return json(experiment());
    }
    if (path.endsWith("/leaderboard")) return json(board);
    if (path.endsWith("/runs"))
      return json(
        list(
          [baselineId, candidateId].map((id) => ({
            id,
            evaluationId: suiteId,
            status: "COMPLETED",
            snapshot: suite,
            createdAt: now,
          })),
        ),
      );
    if (path.endsWith("/comparison")) {
      if (noBaseline && !url.searchParams.has("baselineRunId"))
        return json({ detail: "Evaluation has no configured baseline" }, 422);
      return json(comparison);
    }
    if (path.endsWith("/results"))
      return json({
        ...list([
          result,
          { ...result, id: candidateId, status: "ERROR", score: null, passed: null },
        ]),
      });
    if (path.includes("/evaluation-runs/"))
      return json({
        id: candidateId,
        evaluationId: suiteId,
        status: "COMPLETED",
        snapshot: suite,
        createdAt: now,
        summary: attempts,
        results: [result],
      });
    return json({ detail: `Unhandled endpoint ${path}` }, 500);
  });
  return {
    submitted: () => submitted,
    missingBaseline: () => {
      noBaseline = true;
    },
  };
}
test("experiment wizard validates variants, reviews workload, polls and shows evidence", async ({
  page,
}) => {
  const state = await workspace(page);
  await page.goto("/experiments");
  await page.getByRole("link", { name: "Create experiment", exact: true }).click();
  await page.getByLabel("Evaluation", { exact: true }).selectOption(suiteId);
  await page.getByLabel("Experiment name", { exact: true }).fill("Browser experiment");
  const variant = page.getByRole("group", { name: "Variant candidate", exact: true });
  await variant.getByLabel("Variant name", { exact: true }).fill("baseline");
  await page.getByRole("button", { name: "Review experiment" }).click();
  await expect(page.getByRole("alert")).toContainText("unique");
  await page.getByLabel("Variant name", { exact: true }).nth(1).fill("candidate");
  await page.getByLabel("Target model", { exact: true }).nth(1).fill("model-2");
  await page.getByLabel("Run pairwise arena with the suite judge").check();
  await page.getByLabel("Arena criteria", { exact: true }).fill("Prefer accurate answers.");
  await page.getByRole("button", { name: "Review experiment" }).click();
  await expect(page.getByRole("region", { name: "Experiment review" })).toContainText(
    "Target attempts: 4",
  );
  await page.getByRole("button", { name: "Create and run experiment" }).click();
  await expect(page.getByRole("heading", { name: "Browser experiment" })).toBeVisible();
  expect(state.submitted()?.arena?.criteria).toBe("Prefer accurate answers.");
  expect(state.submitted()?.variants[1].target).toMatchObject({
    model: "model-2",
    prompt: { version: 2 },
    parameters: { temperature: 0 },
  });
  await expect(page.getByRole("table", { name: "Variant leaderboard" })).toBeVisible({
    timeout: 10000,
  });
  await expect(page.getByRole("table", { name: "Variant leaderboard" })).toContainText("Unknown");
  await expect(page.getByRole("region", { name: "Quality cost Pareto plot" })).toContainText(
    "1 variants omitted",
  );
  await page.getByRole("button", { name: "Load case heatmap" }).click();
  await expect(page.getByRole("table", { name: "Variant case heatmap" })).toContainText(
    "2 attempts · 1 errors",
  );
  await expect(page.getByRole("table", { name: "Tool confusion", exact: true })).toContainText(
    "(missing call)",
  );
  expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)).toBe(false);
  await page.reload();
  await expect(page.getByRole("heading", { name: "Browser experiment" })).toBeVisible();
});
test("run comparison shows regressions and gate failures, and handles a missing baseline", async ({
  page,
}) => {
  const state = await workspace(page);
  state.missingBaseline();
  await page.goto(`/runs/${candidateId}/compare`);
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("no configured baseline");
  await page.getByLabel("Baseline run", { exact: true }).selectOption(baselineId);
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByText("Verdict: FAIL", { exact: true })).toBeVisible();
  await expect(page.getByRole("table", { name: "Gate checks" })).toContainText(
    "Score drop exceeds policy",
  );
  await expect(page.getByRole("table", { name: "Case changes" })).toContainText("REGRESSION");
  await page.getByLabel("Change filter").selectOption("IMPROVEMENT");
  await expect(page.getByText("No matching case changes.")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)).toBe(false);
});
test("failed arena remains visible while completed variant statistics can be inspected", async ({
  page,
}) => {
  await workspace(page, true);
  await page.goto(`/experiments/${experimentId}`);
  await expect(page.getByRole("table", { name: "Variant leaderboard" })).toBeVisible({
    timeout: 10000,
  });
  await expect(page.getByRole("alert")).toContainText("Judge unavailable");
  await expect(page.getByText("FAILED", { exact: true })).toBeVisible();
});

test("missing candidate comparison is not labelled as the baseline", async ({ page }) => {
  await workspace(page);
  await page.route("**/leaderboard*", (route) =>
    route.fulfill({
      json: { ...board, entries: board.entries.map((entry) => ({ ...entry, comparison: null })) },
    }),
  );
  await page.goto(`/experiments/${experimentId}`);
  await expect(page.getByRole("table", { name: "Variant leaderboard" })).toBeVisible({
    timeout: 10000,
  });
  await page
    .locator("summary")
    .filter({ hasText: /^baseline$/ })
    .click();
  await expect(page.getByText("Baseline reference; no paired comparison.")).toBeVisible();
  await expect(page.getByText("Baseline reference; no paired comparison.")).toHaveCount(1);
  await page
    .locator("summary")
    .filter({ hasText: /^candidate$/ })
    .click();
  await expect(
    page.getByText("Paired comparison unavailable: baseline or candidate statistics are missing."),
  ).toBeVisible();
});
