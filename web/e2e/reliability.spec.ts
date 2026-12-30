import { expect, type Page, test } from "@playwright/test";
import type { Annotation, MetricCalibration } from "../src/api/generated/models";

const id = "11111111-1111-4111-8111-111111111111";
const resultId = "22222222-2222-4222-8222-222222222222";
const excludedId = "33333333-3333-4333-8333-333333333333";
const now = "2026-12-30T12:00:00Z";
const metric: MetricCalibration = {
  metricId: "exact",
  annotations: 1,
  labeledPairs: 1,
  scoredPairs: 1,
  excluded: 0,
  agreement: 0,
  cohenKappa: 0,
  spearman: null,
  suggestedThreshold: 1,
  suggestedAgreement: 1,
  confusion: { truePositive: 0, falsePositive: 1, trueNegative: 0, falseNegative: 0 },
};
async function workspace(
  page: Page,
  options: {
    active?: boolean;
    reject?: boolean;
    errored?: boolean;
    calibrationError?: boolean;
  } = {},
) {
  let annotation: Annotation | null = null;
  const writes: unknown[] = [];
  const suite = {
    id,
    name: "Calibration suite",
    target: { kind: "LITELLM", profile: "local", model: "model" },
    scorecard: {
      metrics: [{ id: "exact", kind: "EXACT_MATCH", threshold: 0.5, weight: 1, params: {} }],
    },
    repetitions: 1,
    concurrency: 1,
    createdAt: now,
    updatedAt: now,
  };
  const result = {
    id: resultId,
    caseId: id,
    attempt: 1,
    status: options.errored ? "ERROR" : "PASSED",
    score: options.errored ? null : 0.8,
    passed: options.errored ? null : true,
    createdAt: now,
    output: "Hello",
    metricScores: [
      {
        metricId: "exact",
        kind: "EXACT_MATCH",
        status: options.errored ? "ERROR" : "PASSED",
        score: options.errored ? null : 0.8,
        passed: options.errored ? null : true,
        reasoning: "Judge assessment",
      },
    ],
  };
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace("/api/v1", "");
    const json = (value: unknown, status = 200) => route.fulfill({ json: value, status });
    if (path.endsWith("/annotations/exact")) {
      if (request.method() === "GET")
        return annotation ? json(annotation) : json({ detail: "Annotation not found" }, 404);
      writes.push(request.method() === "PUT" ? request.postDataJSON() : "DELETE");
      await new Promise((resolve) => setTimeout(resolve, 150));
      if (options.reject) return json({ detail: "Annotation could not be saved" }, 422);
      if (request.method() === "DELETE") {
        annotation = null;
        return route.fulfill({ status: 204 });
      }
      annotation = {
        resultId,
        metricId: "exact",
        updatedAt: new Date().toISOString(),
        ...request.postDataJSON(),
      };
      return json(annotation);
    }
    if (path.endsWith("/calibration")) {
      if (options.calibrationError) return json({ detail: "Run must be completed" }, 409);
      if (path.startsWith("/evaluations/"))
        return json({
          evaluationId: id,
          runIds: [id],
          excludedRunIds: [excludedId],
          metrics: [metric],
        });
      return json({
        runId: id,
        metrics: [
          annotation
            ? { ...metric, annotations: 1 }
            : {
                ...metric,
                annotations: 0,
                labeledPairs: 0,
                scoredPairs: 0,
                agreement: null,
                cohenKappa: null,
                suggestedThreshold: null,
                suggestedAgreement: null,
                confusion: { truePositive: 0, falsePositive: 0, trueNegative: 0, falseNegative: 0 },
              },
        ],
      });
    }
    if (path.endsWith("/results"))
      return json({ data: [result], pagination: { offset: 0, limit: 20, total: 1 } });
    if (path.endsWith("/trace"))
      return json({
        resultId,
        output: "Hello",
        outputTruncated: false,
        trace: { steps: [] },
        metricTraces: [],
      });
    if (path.endsWith("/reliability"))
      return json({ runId: id, k: 1, passAtK: 1, passHatK: 1, cases: [] });
    if (path === `/evaluation-runs/${id}`)
      return json({
        id,
        evaluationId: id,
        status: options.active ? "RUNNING" : "COMPLETED",
        snapshot: suite,
        createdAt: now,
        summary: { total: 1, passed: 1, failed: 0, errored: 0 },
      });
    if (path === `/evaluations/${id}/cases/${id}`)
      return json({
        id,
        evaluationId: id,
        kind: "SINGLE_TURN",
        input: "Hello",
        expectedOutput: "Hello",
        createdAt: now,
        updatedAt: now,
      });
    return json({ detail: `Unexpected ${path}` }, 404);
  });
  return writes;
}
async function annotate(page: Page) {
  await page.goto(`/runs/${id}`);
  await page.getByRole("button", { name: "Inspect result" }).click();
  await page.getByRole("button", { name: "Annotate exact" }).click();
  await expect(page.getByRole("button", { name: "Save annotation" })).toBeVisible();
}
test("annotations preserve false and zero, replace fields, reload and delete", async ({ page }) => {
  const writes = await workspace(page);
  await annotate(page);
  await page.getByRole("combobox", { name: "Human label" }).selectOption("fail");
  await page.getByLabel("Human score").fill("0");
  await page.getByRole("textbox", { name: "Comment" }).fill("Human review");
  await page.getByRole("button", { name: "Save annotation" }).evaluate((button) => {
    (button as HTMLButtonElement).click();
    (button as HTMLButtonElement).click();
  });
  await expect(page.getByRole("status")).toContainText("Saved annotation");
  expect(writes).toEqual([{ passed: false, score: 0, comment: "Human review" }]);
  await page.reload();
  await page.getByRole("button", { name: "Inspect result" }).click();
  await page.getByRole("button", { name: "Annotate exact" }).click();
  await expect(page.getByLabel("Human score")).toHaveValue("0");
  await page.getByRole("combobox", { name: "Human label" }).selectOption("");
  await page.getByLabel("Human score").fill("0.5");
  await page.getByRole("textbox", { name: "Comment" }).fill("");
  await page.getByRole("button", { name: "Save annotation" }).click();
  await expect.poll(() => writes.length).toBe(2);
  await expect(page.getByRole("button", { name: "Delete annotation" })).toBeEnabled();
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Delete annotation" }).click();
  await expect(page.getByRole("status")).toContainText("No current annotation");
  expect(writes[1]).toEqual({ passed: null, score: 0.5, comment: null });
  expect(writes[2]).toBe("DELETE");
});
test("empty and failed saves preserve the draft; errored metrics explain exclusion", async ({
  page,
}) => {
  const writes = await workspace(page, { reject: true, errored: true });
  await annotate(page);
  await expect(
    page.getByText("This judge metric has no score and will be excluded from calibration."),
  ).toBeVisible();
  await page.getByRole("button", { name: "Save annotation" }).click();
  await expect(page.getByRole("alert")).toContainText("Choose a human label");
  expect(writes).toHaveLength(0);
  await page.getByRole("combobox", { name: "Human label" }).selectOption("pass");
  await page.getByRole("button", { name: "Save annotation" }).click();
  await expect(page.getByRole("alert")).toContainText("could not be saved");
  await expect(page.getByRole("combobox", { name: "Human label" })).toHaveValue("pass");
});
test("calibration distinguishes missing evidence, zero agreement and excluded runs", async ({
  page,
}) => {
  await workspace(page);
  await page.goto(`/runs/${id}/calibration`);
  await expect(page.getByText("No human annotations yet.", { exact: false })).toBeVisible();
  await page.goto(`/evaluations/${id}/calibration`);
  await expect(page.getByText("1 compatible runs · 1 excluded runs")).toBeVisible();
  const panel = page.getByRole("region", { name: "Calibration exact", exact: true });
  await expect(panel).toContainText("0.0%");
  await expect(panel.getByRole("table")).toContainText("1 (false positive)");
  await expect(panel.getByText("—", { exact: true })).toBeVisible();
  await page.getByText("Excluded runs (status or scorecard incompatible)", { exact: true }).click();
  await expect(page.getByRole("link", { name: excludedId })).toHaveAttribute(
    "href",
    `/runs/${excludedId}`,
  );
  expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)).toBe(false);
});
test("active runs cannot be annotated and calibration errors stay visible", async ({ page }) => {
  await workspace(page, { active: true, calibrationError: true });
  await page.goto(`/runs/${id}`);
  await page.getByRole("button", { name: "Inspect result" }).click();
  await expect(page.getByRole("button", { name: "Annotate exact" })).toHaveCount(0);
  await expect(page.getByText("Human annotations require a COMPLETED run.")).toBeVisible();
  await page.goto(`/runs/${id}/calibration`);
  await expect(page.getByRole("alert")).toContainText("Run must be completed");
});
