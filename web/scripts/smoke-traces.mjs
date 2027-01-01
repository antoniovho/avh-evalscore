import assert from "node:assert/strict";
import { chromium, expect } from "@playwright/test";

const origin = process.env.WEB_SMOKE_ORIGIN ?? "http://127.0.0.1:5173";
if (
  process.env.WEB_SMOKE_WRITE !== "1" ||
  !["localhost", "127.0.0.1"].includes(new URL(origin).hostname)
)
  throw new Error(
    "Use WEB_SMOKE_WRITE=1 against the local demo stack. This imports synthetic evidence and creates a suite and offline run.",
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
  const stamp = Date.now();
  const sessionId = `web-w6-${stamp}`;
  const event = {
    id: `event-${stamp}`,
    trace_id: `trace-${stamp}`,
    session_id: sessionId,
    startTime: stamp / 1000,
    endTime: stamp / 1000 + 0.1,
    status: "success",
    model: "external-demo-model",
    messages: [{ role: "user", content: "Ready?" }],
    response: { choices: [{ message: { role: "assistant", content: "READY" } }] },
    prompt_tokens: 3,
    completion_tokens: 1,
    total_tokens: 4,
    response_cost: 0.001,
  };
  const batch = [
    event,
    {
      ...event,
      id: `${event.id}-failed`,
      trace_id: `${event.trace_id}-failed`,
      status: "failure",
      response: null,
      error_str: "Synthetic external provider failure",
    },
  ];
  await page.goto(`${origin}/traces`);
  await page.getByText("Import trace JSON", { exact: true }).click();
  const editor = page.locator(".cm-content");
  await editor.click();
  await page.keyboard.insertText(JSON.stringify(batch));
  await page.getByRole("button", { name: "Import traces", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("2 trace snapshots available");
  const first = await api("POST", "/traces", batch);
  assert.deepEqual(await api("POST", "/traces", batch), first);
  const traces = first.data;
  const normalized = Object.fromEntries(
    ["traceId", "sessionId", "output", "trace"].map((key) => [key, traces[0][key]]),
  );
  await editor.click();
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.insertText(JSON.stringify(normalized));
  await page.getByRole("button", { name: "Import traces", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("1 trace snapshots available");
  await expect(page.getByRole("status").getByRole("link")).toHaveAttribute(
    "href",
    `/traces/${traces[0].id}`,
  );
  await page.getByLabel("Session ID", { exact: true }).fill(sessionId);
  await page.getByRole("button", { name: "Apply filters" }).click();
  for (const trace of traces)
    await page.getByRole("checkbox", { name: `Select ${trace.traceId}`, exact: true }).check();
  const name = `Web trace smoke ${stamp}`;
  const suite = await api("POST", "/evaluations", {
    name,
    target: { kind: "HTTP", profile: "unavailable-offline" },
    scorecard: {
      metrics: [{ id: "exact", kind: "EXACT_MATCH", threshold: 1, weight: 1, params: {} }],
    },
    repetitions: 3,
    concurrency: 1,
  });
  const bindings = [];
  for (const trace of traces) {
    const item = await api("POST", `/evaluations/${suite.id}/cases`, {
      kind: "SINGLE_TURN",
      input: "Ready?",
      expectedOutput: "READY",
    });
    bindings.push({ traceId: trace.id, caseId: item.id });
  }
  await page.getByLabel("Find evaluation", { exact: true }).fill(name);
  await page.getByRole("combobox", { name: "Evaluation", exact: true }).selectOption(suite.id);
  for (const [index, trace] of traces.entries())
    await page
      .getByRole("combobox", { name: `Case for ${trace.traceId}`, exact: true })
      .selectOption(bindings[index].caseId);
  await page.getByRole("button", { name: "Review trace run" }).click();
  await expect(page.getByRole("region", { name: "Trace run review" })).toContainText(
    "2 case bindings",
  );
  await page.screenshot({ path: "/tmp/evalscore-w6-review.png", fullPage: true });
  await page.getByRole("button", { name: "Evaluate selected traces" }).click();
  await expect(page).toHaveURL(/\/runs\/[a-f0-9-]+$/);
  const runId = new URL(page.url()).pathname.split("/").at(-1);
  await expect(page.getByText("COMPLETED", { exact: true })).toBeVisible({ timeout: 60000 });
  const run = await api("GET", `/evaluation-runs/${runId}`);
  assert.equal(run.executionMode, "IMPORTED");
  assert.equal(run.snapshot.repetitions, 1);
  assert.equal((await api("GET", `/evaluations/${suite.id}`)).repetitions, 3);
  assert.deepEqual(run.traceBindings, bindings);
  const results = await api("GET", `/evaluation-runs/${runId}/results`);
  assert.deepEqual(results.data.map((item) => item.status).sort(), ["ERROR", "PASSED"]);
  assert.equal(run.summary.total, 2);
  assert.equal(run.summary.passed, 1);
  assert.equal(run.summary.failed, 0);
  assert.equal(run.summary.errored, 1);
  const summary = page.getByRole("region", { name: "Run summary" });
  await expect(
    summary
      .locator("article")
      .filter({ has: page.getByText("Pass rate", { exact: true }) })
      .locator("strong"),
  ).toHaveText("50.0%");
  await expect(summary).toContainText("1 / 0 / 1");
  const reliability = await api("GET", `/evaluation-runs/${runId}/reliability?k=1`);
  assert.equal(reliability.passAtK, 0.5);
  assert.equal(reliability.passHatK, 0.5);
  await page.getByText("Imported evidence bindings", { exact: true }).click();
  await page.getByRole("link", { name: `Snapshot ${traces[0].id}` }).click();
  await expect(
    page.getByRole("heading", { name: `Trace ${traces[0].traceId}`, exact: true }),
  ).toBeVisible();
  await page.screenshot({ path: "/tmp/evalscore-w6-detail.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
  await page.screenshot({ path: "/tmp/evalscore-w6-mobile.png", fullPage: true });
  assert.deepEqual(errors, []);
  console.log(
    JSON.stringify({
      run: `${origin}/runs/${runId}`,
      traces: traces.map((trace) => `${origin}/traces/${trace.id}`),
      results: ["ERROR", "PASSED"],
      target: "unavailable-offline (not invoked)",
    }),
  );
} finally {
  await browser.close();
}
