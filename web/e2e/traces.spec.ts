import { expect, type Page, test } from "@playwright/test";
import type { ImportedTrace } from "../src/api/generated/models";

const id = "11111111-1111-4111-8111-111111111111";
const second = "22222222-2222-4222-8222-222222222222";
const runId = "33333333-3333-4333-8333-333333333333";
const now = "2026-12-30T12:00:00Z";
const traces: ImportedTrace[] = [id, second].map((uuid, index) => ({
  id: uuid,
  traceId: `external-${index + 1}`,
  sessionId: "session-a",
  output: index ? "" : "READY",
  trace: { steps: [] },
  createdAt: now,
}));
async function workspace(page: Page, reject = false) {
  const writes: { path: string; body: unknown }[] = [];
  const suite = {
    id,
    name: "Offline suite",
    target: { kind: "HTTP", profile: "unavailable" },
    scorecard: {
      metrics: [{ id: "exact", kind: "EXACT_MATCH", threshold: 1, weight: 1, params: {} }],
    },
    repetitions: 3,
    concurrency: 1,
    createdAt: now,
    updatedAt: now,
  };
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
      await new Promise((resolve) => setTimeout(resolve, 150));
      if (reject) return json({ detail: "Selected evidence is unavailable" }, 422);
      return json(path === "/traces" ? { data: [traces[0]] } : { id: runId }, 202);
    }
    if (path === "/traces") {
      const filter = url.searchParams.get("traceId");
      return json(
        list(
          filter ? traces.filter((trace) => trace.traceId === filter) : [traces[offset ? 1 : 0]],
          filter ? traces.filter((trace) => trace.traceId === filter).length : 11,
        ),
      );
    }
    if (path.startsWith("/traces/")) return json(traces.find((trace) => path.endsWith(trace.id)));
    if (path === "/evaluations") return json(list([suite]));
    if (path === `/evaluations/${id}`) return json(suite);
    if (path.endsWith("/cases"))
      return json(
        list(
          [
            {
              id: offset ? second : id,
              kind: "SINGLE_TURN",
              input: "Ready?",
              expectedOutput: "READY",
            },
          ],
          11,
        ),
      );
    if (path === `/evaluation-runs/${runId}`)
      return json({
        id: runId,
        evaluationId: id,
        status: "COMPLETED",
        snapshot: suite,
        executionMode: "IMPORTED",
        traceBindings: [{ caseId: id, traceId: id }],
        createdAt: now,
        summary: { total: 1, passed: 1, failed: 0, errored: 0 },
      });
    if (path.endsWith("/results")) return json(list([]));
    if (path.endsWith("/reliability"))
      return json({ runId, k: 1, passAtK: 1, passHatK: 1, cases: [] });
    return json({ detail: `Unexpected ${path}` }, 404);
  });
  return writes;
}
test("trace selection column stays compact", async ({ page }) => {
  await workspace(page);
  await page.goto("/traces");
  const checkbox = page.getByRole("checkbox", { name: "Select external-1" });
  await expect(checkbox).toBeVisible();
  const table = page.getByRole("table", { name: "Imported trace snapshots" });
  const selection = table.getByRole("columnheader", { name: "Select", exact: true });
  const columnBounds = await selection.boundingBox();
  const tableBounds = await table.boundingBox();
  if (!columnBounds || !tableBounds) throw new Error("Trace table is not visible");
  expect(columnBounds.width).toBeLessThan(96);
  expect(columnBounds.width / tableBounds.width).toBeLessThan(0.25);
  await checkbox.check();
  await expect(checkbox).toBeChecked();
});

test("paginated selection persists across filters and binds distinct cases", async ({ page }) => {
  const writes = await workspace(page);
  await page.goto("/traces");
  await page.getByRole("checkbox", { name: "Select external-1" }).check();
  await page.getByRole("button", { name: "Next", exact: true }).first().click();
  await page.getByRole("checkbox", { name: "Select external-2" }).check();
  await page.getByLabel("External trace ID", { exact: true }).fill("missing");
  await page.getByRole("button", { name: "Apply filters" }).click();
  await expect(page.getByText("No imported traces match these filters.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "2 selected snapshots" })).toBeVisible();
  await page.getByRole("combobox", { name: "Evaluation", exact: true }).selectOption(id);
  await page.getByRole("combobox", { name: "Case for external-1", exact: true }).selectOption(id);
  await page.getByRole("combobox", { name: "Case for external-2", exact: true }).selectOption(id);
  await page.getByRole("button", { name: "Review trace run" }).click();
  await expect(page.getByRole("alert")).toContainText("only once");
  expect(writes).toHaveLength(0);
  await page.getByRole("button", { name: "Next", exact: true }).last().click();
  await page
    .getByRole("combobox", { name: "Case for external-2", exact: true })
    .selectOption(second);
  await page.getByRole("button", { name: "Review trace run" }).click();
  await expect(page.getByRole("region", { name: "Trace run review" })).toContainText(
    "1 attempt per case",
  );
  await page.getByRole("button", { name: "Evaluate selected traces" }).evaluate((button) => {
    (button as HTMLButtonElement).click();
    (button as HTMLButtonElement).click();
  });
  await expect(page).toHaveURL(new RegExp(`/runs/${runId}$`));
  expect(writes).toEqual([
    {
      path: `/evaluations/${id}/trace-runs`,
      body: {
        bindings: [
          { traceId: id, caseId: id },
          { traceId: second, caseId: second },
        ],
      },
    },
  ]);
  await expect(
    page.getByText("IMPORTED · External evidence evaluated without invoking the target."),
  ).toBeVisible();
  await page.getByText("Imported evidence bindings", { exact: true }).click();
  await expect(page.getByRole("link", { name: `Snapshot ${id}` })).toHaveAttribute(
    "href",
    `/traces/${id}`,
  );
});
test("detail exposes missing output and scheduling errors preserve bindings", async ({ page }) => {
  const writes = await workspace(page, true);
  await page.goto(`/traces/${second}`);
  await expect(
    page.getByText("No final text: evaluation will produce an ERROR result."),
  ).toBeVisible();
  await page.getByRole("combobox", { name: "Evaluation", exact: true }).selectOption(id);
  await page.getByRole("combobox", { name: "Case for external-2", exact: true }).selectOption(id);
  await page.getByRole("button", { name: "Review trace run" }).click();
  await page.getByRole("button", { name: "Evaluate selected traces" }).click();
  await expect(page.getByRole("alert")).toContainText("Selected evidence is unavailable");
  await expect(
    page.getByRole("combobox", { name: "Case for external-2", exact: true }),
  ).toHaveValue(id);
  expect(writes).toHaveLength(1);
  expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)).toBe(false);
  expect(
    await page
      .getByRole("combobox", { name: "Evaluation", exact: true })
      .evaluate((element) => element.getBoundingClientRect().right <= innerWidth),
  ).toBe(true);
});
test("JSON import validates locally and links the stored snapshot", async ({ page }) => {
  const writes = await workspace(page);
  await page.goto("/traces");
  await page.getByText("Import trace JSON", { exact: true }).click();
  const editor = page.locator(".cm-content");
  await editor.click();
  await page.keyboard.insertText("{}");
  await page.getByRole("button", { name: "Import traces", exact: true }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  expect(writes).toHaveLength(0);
  await editor.click();
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.insertText(
    JSON.stringify({ traceId: "external-1", output: "READY", trace: { steps: [] } }),
  );
  await page.getByRole("button", { name: "Import traces", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("1 trace snapshots available");
  expect(writes).toHaveLength(1);
  await page.getByRole("status").getByRole("link", { name: "external-1" }).click();
  await expect(page.getByRole("heading", { name: "Trace external-1" })).toBeVisible();
});
