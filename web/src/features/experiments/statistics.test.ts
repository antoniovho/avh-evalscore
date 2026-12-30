import { describe, expect, it } from "vitest";
import type { EvaluationResult, LeaderboardEntry } from "../../api/generated/models";
import { caseScores, delta, paretoPoints, parseExperiment } from "./statistics";
import { variantDraft, variantRequest } from "./variant-editor";

const target = {
  kind: "LITELLM" as const,
  profile: "local",
  model: "model",
  prompt: {
    source: "LOCAL" as const,
    promptId: "11111111-1111-4111-8111-111111111111",
    version: 2,
  },
  parameters: { temperature: 0 },
};
const request = {
  name: "Experiment",
  evaluationId: "11111111-1111-4111-8111-111111111111",
  baselineVariant: "baseline",
  variants: [
    { name: "baseline", target },
    { name: "candidate", target },
  ],
};
describe("experiment validation and statistics", () => {
  it("preserves prompt, parameters and model in variant roundtrips", () => {
    expect(variantRequest(variantDraft("baseline", target))).toEqual({ name: "baseline", target });
    expect(parseExperiment(request).variants[0].target).toEqual({ ...target, maxAgentTurns: 5 });
  });
  it("rejects duplicate names, absent baseline and out-of-contract repetitions", () => {
    expect(() =>
      parseExperiment({ ...request, variants: [request.variants[0], request.variants[0]] }),
    ).toThrow("unique");
    expect(() => parseExperiment({ ...request, baselineVariant: "absent" })).toThrow("baseline");
    expect(() => parseExperiment({ ...request, repetitions: 11 })).toThrow();
    expect(() => variantRequest({ ...variantDraft("bad", target), options: "[]" })).toThrow(
      "object",
    );
  });
  it("counts errors without turning unknown scores into zero", () => {
    const result = (
      caseId: string,
      score: number | null,
      status: EvaluationResult["status"],
    ): EvaluationResult => ({
      id: crypto.randomUUID(),
      caseId,
      score,
      status,
      attempt: 1,
      passed: status === "PASSED",
      reasoning: null,
      metricScores: [],
      createdAt: "2026-12-29T12:00:00Z",
    });
    const scores = caseScores([
      result("a", 0, "FAILED"),
      result("a", 1, "PASSED"),
      result("a", null, "ERROR"),
      result("b", null, "ERROR"),
    ]);
    expect(scores.get("a")).toEqual({ score: 0.5, attempts: 3, errors: 1 });
    expect(scores.get("b")).toEqual({ score: null, attempts: 1, errors: 1 });
    expect(scores.has("absent")).toBe(false);
  });
  it("omits unknown dimensions from Pareto plotting but keeps real zero values", () => {
    const entry: LeaderboardEntry = {
      variant: "zero",
      runId: "run",
      runStatus: "COMPLETED",
      rank: 1,
      attempts: { total: 1, passed: 0, failed: 1, errored: 0 },
      score: { mean: 0, lower: 0, upper: 0 },
      meanCostUsd: 0,
      latencyMs: { p50: 0, p95: 0 },
      metrics: [],
      wins: 0,
      losses: 0,
      ties: 0,
      pareto: true,
      toolConfusion: [],
    };
    expect(
      paretoPoints([entry, { ...entry, meanCostUsd: null }, { ...entry, latencyMs: undefined }]),
    ).toEqual([{ variant: "zero", quality: 0, cost: 0, latency: 0, pareto: true }]);
  });
  it("formats signed percentage-point deltas without conflating null with zero", () => {
    expect(delta(null)).toBe("—");
    expect(delta(0)).toBe("0.0 pp");
    expect(delta(0.1)).toBe("+10.0 pp");
    expect(delta(-0.2)).toBe("-20.0 pp");
  });
});
