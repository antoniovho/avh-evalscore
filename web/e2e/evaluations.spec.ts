import { expect, type Page, test } from "@playwright/test";
import type {
  CreateEvaluationCaseRequest,
  Evaluation,
  EvaluationCase,
  EvaluationResult,
  EvaluationRun,
} from "../src/api/generated/models";

const suiteId = "11111111-1111-4111-8111-111111111111";
const runId = "22222222-2222-4222-8222-222222222222";
const caseId = "33333333-3333-4333-8333-333333333333";
const now = "2026-12-29T12:00:00Z";
const exact = { id: "exact", kind: "EXACT_MATCH" as const, threshold: 1, weight: 1, params: {} };

async function workspace(page: Page, initialStatus: EvaluationRun["status"] = "COMPLETED") {
  let suite: Evaluation = {
    id: suiteId,
    name: "Support quality",
    target: { kind: "HTTP", profile: "service" },
    scorecard: { metrics: [exact] },
    repetitions: 1,
    concurrency: 1,
    createdAt: now,
    updatedAt: now,
  };
  let cases: EvaluationCase[] = [
    {
      id: caseId,
      kind: "SINGLE_TURN",
      input: "Say hello",
      expectedOutput: "Hello",
      createdAt: now,
      updatedAt: now,
    },
  ];
  let status = initialStatus;
  let baseline: string | null = null;
  let runReads = 0;
  const result: EvaluationResult = {
    id: "44444444-4444-4444-8444-444444444444",
    caseId,
    attempt: 1,
    status: "PASSED",
    score: 1,
    passed: true,
    reasoning: "Matches",
    output: "Hello preview",
    outputTruncated: true,
    createdAt: now,
    metricScores: [
      {
        metricId: "exact",
        kind: "EXACT_MATCH",
        status: "PASSED",
        score: 1,
        passed: true,
        reasoning: "Matches",
        judgeCostUsd: 0,
        decisionAudit: [
          {
            stepId: "model-1",
            availableTools: ["search"],
            chosenAction: "Answer directly",
            verdict: "OPTIMAL",
            reason: "No tool needed",
          },
        ],
      },
    ],
  };
  const failed: EvaluationResult = {
    ...result,
    id: "55555555-5555-4555-8555-555555555555",
    status: "ERROR",
    score: null,
    passed: null,
    reasoning: null,
    output: null,
    errorCode: "TARGET_ERROR",
    errorMessage: "Target unavailable",
    metricScores: [],
  };
  const run = (): EvaluationRun => ({
    id: runId,
    evaluationId: suiteId,
    status,
    snapshot: suite,
    createdAt: now,
    startedAt: now,
    finishedAt: status === "COMPLETED" ? "2026-12-29T12:00:02Z" : undefined,
    summary: { total: 2, passed: 1, failed: 0, errored: 1 },
    results: [result, failed],
  });
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();
    const json = (value: unknown, statusCode = 200) =>
      route.fulfill({ status: statusCode, json: value });
    if (path === "/api/v1/catalog/metrics")
      return json({
        data: [
          {
            kind: "EXACT_MATCH",
            name: "Exact match",
            family: "RESPONSE",
            description: "Compare output against the reference.",
            requiresJudge: false,
            parameters: [],
            caseRequirements: [{ caseKind: "SINGLE_TURN", requiredFields: ["expectedOutput"] }],
          },
        ],
      });
    if (path === "/api/v1/catalog/target-profiles")
      return json({ data: [{ name: "service", kind: "HTTP", modelSelection: false }] });
    if (path === "/api/v1/catalog/judge-profiles") return json({ data: [] });
    if (path === "/api/v1/evaluations") {
      if (method === "POST") {
        suite = { ...suite, ...request.postDataJSON() };
        return json(suite, 201);
      }
      return json({ data: [suite], pagination: { offset: 0, limit: 10, total: 1 } });
    }
    if (path === `/api/v1/evaluations/${suiteId}`) {
      if (method === "PATCH") suite = { ...suite, ...request.postDataJSON() };
      return json(suite);
    }
    if (path.endsWith("/baseline")) {
      if (method === "PUT") baseline = request.postDataJSON().runId;
      if (method === "DELETE") {
        baseline = null;
        return route.fulfill({ status: 204 });
      }
      return baseline
        ? json({ evaluationId: suiteId, runId: baseline })
        : json({ detail: "No baseline" }, 404);
    }
    if (path.endsWith("/cases:import")) {
      const imported =
        request
          .postData()
          ?.trim()
          .split("\n")
          .map((line) => JSON.parse(line) as CreateEvaluationCaseRequest) ?? [];
      cases.push(
        ...imported.map((item) => ({
          ...item,
          expectedOutput: item.expectedOutput ?? null,
          id: crypto.randomUUID(),
          createdAt: now,
          updatedAt: now,
        })),
      );
      return json({ importedCount: imported.length });
    }
    if (path.endsWith("/cases:export"))
      return route.fulfill({
        contentType: "application/x-ndjson",
        body: cases
          .map(({ id: _id, createdAt: _created, updatedAt: _updated, ...item }) =>
            JSON.stringify(item),
          )
          .join("\n"),
      });
    if (path.endsWith("/cases")) {
      if (method === "POST") {
        const item = {
          ...request.postDataJSON(),
          id: crypto.randomUUID(),
          createdAt: now,
          updatedAt: now,
        };
        cases.push(item);
        return json(item, 201);
      }
      const offset = Number(url.searchParams.get("offset"));
      return json({
        data: cases.slice(offset, offset + 10),
        pagination: { offset, limit: 10, total: cases.length },
      });
    }
    if (path.includes("/cases/") && !path.endsWith("/runs")) {
      const id = path.split("/").at(-1);
      const item = cases.find((entry) => entry.id === id);
      if (!item) return json({ detail: "Case not found" }, 404);
      if (method === "PATCH") {
        const updated = { ...item, ...request.postDataJSON() };
        cases = cases.map((entry) => (entry.id === id ? updated : entry));
        return json(updated);
      }
      return json(item);
    }
    if (path.endsWith("/runs")) {
      if (method === "POST") {
        status = "CREATED";
        runReads = 0;
        return json(run(), 202);
      }
      return json({ data: [run()], pagination: { offset: 0, limit: 10, total: 1 } });
    }
    if (path.endsWith("/cancellations")) {
      status = "CANCELLED";
      return json(run());
    }
    if (path === `/api/v1/evaluation-runs/${runId}`) {
      if (status === "CREATED" && runReads++ > 0) status = "COMPLETED";
      return json(run());
    }
    if (path.endsWith("/reliability"))
      return json({ runId, k: 1, passAtK: 0.5, passHatK: 0.5, cases: [] });
    if (path.endsWith("/results")) {
      const data = [result, failed].filter(
        (item) => !url.searchParams.get("status") || item.status === url.searchParams.get("status"),
      );
      return json({ data, pagination: { offset: 0, limit: 20, total: data.length } });
    }
    if (path.endsWith("/trace"))
      return json({
        resultId: result.id,
        output: "Hello complete persisted output",
        outputTruncated: false,
        trace: {
          steps: [
            {
              id: "model-1",
              kind: "MODEL",
              name: "answer",
              input: "Say hello",
              output: "Hello complete persisted output",
              startedAt: now,
              finishedAt: "2026-12-29T12:00:01Z",
              status: "COMPLETED",
              usage: { promptTokens: 2, completionTokens: 3, totalTokens: 5 },
              costUsd: null,
            },
          ],
        },
        metricTraces: [],
      });
    return json({ detail: `Unhandled test endpoint ${method} ${path}` }, 500);
  });
  return { getCases: () => cases, getSuite: () => suite };
}

test("create and edit a suite, author a case, run it and inspect complete evidence", async ({
  page,
}) => {
  const state = await workspace(page);
  await page.goto("/evaluations/new");
  await page.getByLabel("Name", { exact: true }).fill("Browser-authored suite");
  await page.getByLabel("Target kind").selectOption("HTTP");
  await page.getByLabel("Target profile").selectOption("service");
  await page.getByRole("button", { name: "Add metric" }).click();
  await page.getByRole("button", { name: "Save evaluation" }).click();
  await expect(page.getByRole("heading", { name: "Browser-authored suite" })).toBeVisible();
  expect(state.getSuite().scorecard.metrics[0].kind).toBe("EXACT_MATCH");
  await page.getByRole("button", { name: "Definition & scorecard" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Edited suite");
  await page.getByRole("button", { name: "Save evaluation" }).click();
  await expect(page.getByRole("heading", { name: "Edited suite" })).toBeVisible();
  await page.getByRole("button", { name: "Add case", exact: true }).click();
  await page.getByLabel("Input", { exact: true }).fill("New question");
  await page.getByLabel("Expected output").fill("New answer");
  await page.getByRole("button", { name: "Save case" }).click();
  await expect(page.getByText("New question", { exact: true })).toBeVisible();
  await page
    .getByRole("row")
    .filter({ hasText: "New question" })
    .getByRole("button", { name: "Edit case" })
    .click();
  await page.getByLabel("Input", { exact: true }).fill("Edited question");
  await page.getByRole("button", { name: "Save case" }).click();
  await expect(page.getByText("Edited question", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Run evaluation", exact: true }).click();
  await expect(page.getByText("COMPLETED", { exact: true })).toBeVisible({ timeout: 10000 });
  await expect(page.getByRole("region", { name: "Run summary" })).toContainText("50.0%");
  await page.getByRole("button", { name: "Set as baseline" }).click();
  await expect(page.getByText("This run is now the evaluation baseline.")).toBeVisible();
  await page.getByRole("button", { name: "Inspect result" }).first().click();
  await expect(page.getByRole("dialog")).toContainText("Hello complete persisted output");
  await page.getByRole("dialog").getByText("MODEL", { exact: true }).click();
  await expect(page.getByText("No tool needed", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByLabel("Status", { exact: true }).selectOption("ERROR");
  await expect(page.getByRole("table", { name: "Result attempts" }).getByRole("row")).toHaveCount(
    2,
  );
  await expect(page.getByRole("table", { name: "Result attempts" })).toContainText("—");
  await expect(page.getByRole("table", { name: "Result attempts" })).not.toContainText("0.0%");
  await page.goto(`/evaluations/${suiteId}`);
  await page.getByRole("button", { name: "Clear baseline" }).click();
  await expect(page.getByText("Not configured", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: "Clear baseline" })).toHaveCount(0);
});

test("JSONL import/export validates locally and invalid records are not sent", async ({ page }) => {
  const state = await workspace(page);
  await page.goto(`/evaluations/${suiteId}`);
  await page.getByLabel("Import JSONL", { exact: true }).setInputFiles({
    name: "invalid.jsonl",
    mimeType: "application/x-ndjson",
    buffer: Buffer.from("{}"),
  });
  await expect(page.getByRole("alert")).toContainText("line 1");
  expect(state.getCases()).toHaveLength(1);
  await page.getByLabel("Import JSONL", { exact: true }).setInputFiles({
    name: "cases.jsonl",
    mimeType: "application/x-ndjson",
    buffer: Buffer.from(
      '{"kind":"SINGLE_TURN","input":"Imported question","expectedOutput":"Answer"}\n',
    ),
  });
  await expect(page.getByText("1 cases imported.")).toBeVisible();
  await expect(page.getByText("Imported question", { exact: true })).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export JSONL" }).click();
  expect((await download).suggestedFilename()).toBe(`evaluation-${suiteId}.jsonl`);
  await page.getByRole("button", { name: "Runs", exact: true }).click();
  await expect(page.getByRole("table", { name: "Run history" })).toContainText("COMPLETED");
});

test("active runs can be cancelled and failures do not look like scored passes", async ({
  page,
}) => {
  await workspace(page, "RUNNING");
  await page.goto(`/runs/${runId}`);
  page.on("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Cancel run" }).click();
  await expect(page.getByText("CANCELLED", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Set as baseline" })).not.toBeVisible();
  await page.getByLabel("Status", { exact: true }).selectOption("ERROR");
  await page.getByRole("button", { name: "Inspect result" }).click();
  await expect(page.getByRole("dialog")).toContainText("TARGET_ERROR: Target unavailable");
});

test("multi-turn and trajectory editors preserve their discriminated request fields", async ({
  page,
}) => {
  const state = await workspace(page);
  await page.goto(`/evaluations/${suiteId}`);
  const editJson = async (label: string, value: unknown) => {
    await page.getByRole("group", { name: label }).locator(".cm-content").click();
    await page.keyboard.press("ControlOrMeta+A");
    await page.keyboard.insertText(JSON.stringify(value));
  };
  await page.getByRole("button", { name: "Add case", exact: true }).click();
  await page.getByLabel("Case kind").selectOption("MULTI_TURN");
  await editJson("Conversation messages", [{ role: "user", content: "Conversation input" }]);
  await page.getByRole("button", { name: "Save case" }).click();
  await expect(page.getByText("Conversation input", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Add case", exact: true }).click();
  await page.getByLabel("Case kind").selectOption("TRAJECTORY");
  await page.getByLabel("Input", { exact: true }).fill("Agent question");
  await editJson("Trajectory expectations", {
    expectedSteps: [{ kind: "TOOL", name: "search" }],
    strictOrder: true,
  });
  await page.getByRole("button", { name: "Save case" }).click();
  await expect(page.getByText("Agent question", { exact: true })).toBeVisible();
  expect(state.getCases().map((item) => item.kind)).toEqual([
    "SINGLE_TURN",
    "MULTI_TURN",
    "TRAJECTORY",
  ]);
});
