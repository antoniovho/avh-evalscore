import { describe, expect, it } from "vitest";
import type { MetricDefinition } from "../../api/generated/models";
import { parseCase, parseEvaluation, validateJsonl } from "./validation";

const exact: MetricDefinition = {
  kind: "EXACT_MATCH",
  name: "Exact match",
  description: "Compare output",
  family: "RESPONSE",
  requiresJudge: false,
  parameters: [],
  caseRequirements: [{ caseKind: "SINGLE_TURN", requiredFields: ["expectedOutput"] }],
};
const request = {
  name: "Support",
  target: { kind: "HTTP", profile: "service" },
  scorecard: {
    metrics: [{ id: "exact", kind: "EXACT_MATCH", threshold: 1, weight: 1, params: {} }],
  },
};
describe("evaluation authoring validation", () => {
  it("accepts deterministic scorecards without a judge and supplies defaults", () => {
    expect(parseEvaluation(request, [exact])).toMatchObject({ repetitions: 1, concurrency: 1 });
  });
  it("rejects duplicate identifiers and unavailable metrics", () => {
    expect(() =>
      parseEvaluation(
        {
          ...request,
          scorecard: { metrics: [...request.scorecard.metrics, ...request.scorecard.metrics] },
        },
        [exact],
      ),
    ).toThrow("duplicated");
    expect(() => parseEvaluation(request, [])).toThrow("not available");
  });
  it("requires a judge when the catalog says so", () => {
    expect(() => parseEvaluation(request, [{ ...exact, requiresJudge: true }])).toThrow(
      "requires a judge",
    );
  });
  it.each([-0.1, 1.1])("rejects out-of-range threshold %s", (threshold) => {
    expect(() =>
      parseEvaluation(
        { ...request, scorecard: { metrics: [{ ...request.scorecard.metrics[0], threshold }] } },
        [exact],
      ),
    ).toThrow();
  });
  it("validates required parameters and their types from the catalog", () => {
    const catalog: MetricDefinition[] = [
      {
        ...exact,
        parameters: [
          { name: "pattern", type: "STRING", isRequired: true, description: "Match pattern" },
        ],
      },
    ];
    expect(() => parseEvaluation(request, catalog)).toThrow("pattern is required");
    expect(() =>
      parseEvaluation(
        {
          ...request,
          scorecard: { metrics: [{ ...request.scorecard.metrics[0], params: { pattern: 123 } }] },
        },
        catalog,
      ),
    ).toThrow("must be string");
    expect(
      parseEvaluation(
        {
          ...request,
          scorecard: {
            metrics: [{ ...request.scorecard.metrics[0], params: { pattern: "hello" } }],
          },
        },
        catalog,
      ).scorecard.metrics[0].params,
    ).toEqual({ pattern: "hello" });
  });
});

describe("cases and JSONL", () => {
  it.each([
    { kind: "SINGLE_TURN", input: "Question", expectedOutput: "Answer" },
    { kind: "MULTI_TURN", messages: [{ role: "user", content: "Question" }] },
    {
      kind: "TRAJECTORY",
      input: "Question",
      trajectory: { expectedSteps: [{ kind: "TOOL", name: "search" }] },
    },
  ])("accepts $kind cases", (value) => {
    expect(parseCase(value).kind).toBe(value.kind);
  });
  it("preserves variables and simulated tool expectations", () => {
    const value = {
      kind: "SINGLE_TURN",
      input: "Question",
      variables: { name: "Ada" },
      expectedTools: [{ name: "search", arguments: { query: "hello" } }],
      context: ["Reference"],
    };
    expect(parseCase(value)).toMatchObject(value);
  });
  it("validates every JSONL record and bounds import size", () => {
    const line = JSON.stringify({ kind: "SINGLE_TURN", input: "Hello" });
    expect(validateJsonl(`${line}\n\n${line}\n`)).toBe(2);
    expect(() => validateJsonl(`${line}\n{}`)).toThrow("line 2");
    expect(() => validateJsonl("")).toThrow("between 1");
    expect(() => validateJsonl(`${line}\n`.repeat(1001))).toThrow("1,000");
    expect(() => validateJsonl("x".repeat(5 * 1024 * 1024 + 1))).toThrow("5 MiB");
  });
});
