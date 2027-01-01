import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { chromium, expect } from "@playwright/test";

// This opt-in smoke creates a synthetic suite and invokes the local demo target.
const origin = process.env.WEB_SMOKE_ORIGIN ?? "http://127.0.0.1:5173";
if (
  process.env.WEB_SMOKE_WRITE !== "1" ||
  !["localhost", "127.0.0.1"].includes(new URL(origin).hostname)
) {
  throw new Error(
    "Use WEB_SMOKE_WRITE=1 against the local demo stack. This creates a persistent smoke suite.",
  );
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
  await page.goto(`${origin}/evaluations/new`);
  const name = `Web smoke ${new Date().toISOString()}`;
  await page.getByLabel("Name", { exact: true }).fill(name);
  await page
    .getByLabel("Target profile")
    .selectOption(process.env.WEB_SMOKE_PROFILE ?? "local-gateway");
  await page.getByLabel("Target model").fill(process.env.WEB_SMOKE_MODEL ?? "local-model");
  await page.getByRole("button", { name: "Add metric" }).click();
  await page.getByLabel("Metric 1", { exact: true }).selectOption("EXACT_MATCH");
  await page
    .getByText("Advanced target options (parameters, prompt reference, simulated tools)", {
      exact: true,
    })
    .click();
  await page
    .getByRole("group", { name: "Advanced target options", exact: true })
    .locator(".cm-content")
    .click();
  await page.keyboard.press("ControlOrMeta+A");
  await page.keyboard.insertText(JSON.stringify({ parameters: { temperature: 0, maxTokens: 32 } }));
  await page.getByRole("button", { name: "Save evaluation" }).click();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
  const suiteUrl = page.url();
  console.log("Created suite:", suiteUrl);
  await page.getByRole("button", { name: "Add case", exact: true }).click();
  await page.getByLabel("Input", { exact: true }).fill("Reply exactly Hello.");
  await page.getByLabel("Expected output").fill("Hello");
  await page.getByRole("button", { name: "Save case" }).click();
  await expect(page.getByText("Reply exactly Hello.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Edit case", exact: true }).click();
  await page.getByLabel("Input", { exact: true }).fill("Reply with exactly one word: Hello");
  await page.getByRole("button", { name: "Save case" }).click();
  await expect(page.getByText("Reply with exactly one word: Hello", { exact: true })).toBeVisible();
  const downloading = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export JSONL" }).click();
  const path = await (await downloading).path();
  assert(path);
  const exported = await readFile(path, "utf8");
  assert.equal(JSON.parse(exported.trim()).input, "Reply with exactly one word: Hello");
  await page.getByLabel("Import JSONL", { exact: true }).setInputFiles({
    name: "roundtrip.jsonl",
    mimeType: "application/x-ndjson",
    buffer: Buffer.from(exported),
  });
  await expect(page.getByText("1 cases imported.")).toBeVisible();
  await page.getByRole("button", { name: "Run evaluation", exact: true }).click();
  await expect(page.getByText("COMPLETED", { exact: true })).toBeVisible({ timeout: 180000 });
  const runUrl = page.url();
  const run = await page.evaluate(async () => {
    const response = await fetch(`/api/v1/evaluation-runs/${location.pathname.split("/").at(-1)}`, {
      headers: { Authorization: "Bearer local-development" },
    });
    if (!response.ok) throw new Error("Could not verify completed run");
    return response.json();
  });
  assert.equal(run.summary.total, 2);
  assert.equal(run.summary.errored, 0);
  assert.equal(run.results.length, 2);
  const expectedPassed = run.results.filter((result) => result.output.trim() === "Hello").length;
  assert.equal(run.summary.passed, expectedPassed);
  assert.equal(run.summary.failed, 2 - expectedPassed);
  for (const result of run.results) {
    assert.equal(result.score, result.output.trim() === "Hello" ? 1 : 0);
    assert.equal(result.status, result.output.trim() === "Hello" ? "PASSED" : "FAILED");
  }
  await expect(
    page
      .getByRole("region", { name: "Run summary" })
      .locator("article")
      .filter({ has: page.getByText("Pass rate", { exact: true }) })
      .locator("strong"),
  ).toHaveText(`${(expectedPassed * 50).toFixed(1)}%`);
  console.log("Completed run:", runUrl, JSON.stringify(run.summary));
  await page.getByRole("button", { name: "Set as baseline" }).click();
  await expect(page.getByText("This run is now the evaluation baseline.")).toBeVisible();
  await page.getByRole("button", { name: "Inspect result" }).first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByRole("dialog").getByText("MODEL", { exact: true }).first()).toBeVisible();
  await page.screenshot({ path: "/tmp/evalscore-w2-evidence.png", fullPage: true });
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.screenshot({ path: "/tmp/evalscore-w2-run.png", fullPage: true });
  await page.goto(suiteUrl);
  await page.getByRole("button", { name: "Runs", exact: true }).click();
  await expect(page.getByRole("table", { name: "Run history" })).toContainText("COMPLETED");
  await page.getByRole("button", { name: "Clear baseline" }).click();
  await expect(page.getByText("Not configured", { exact: false })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(runUrl);
  await expect(page.getByRole("heading", { name: /^Run / })).toBeVisible();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
  await page.screenshot({ path: "/tmp/evalscore-w2-mobile.png", fullPage: true });
  assert.deepEqual(errors, [], "Browser errors");
  console.log("JSONL roundtrip, baseline, evidence, history and mobile smoke passed.");
} finally {
  await browser.close();
}
