import { describe, expect, it } from "vitest";
import { parseTraceImport, traceRunRequest } from "./validation";

const id = "11111111-1111-4111-8111-111111111111";
describe("trace import and binding validation", () => {
  it("accepts normalized evidence, including absent output", () => {
    expect(
      parseTraceImport(JSON.stringify({ traceId: "external", output: "", trace: { steps: [] } })),
    ).toMatchObject({ output: "" });
  });
  it("rejects malformed, oversized and invalid JSON", () => {
    expect(() => parseTraceImport("{")).toThrow();
    expect(() => parseTraceImport("{}")).toThrow();
    expect(() => parseTraceImport("x".repeat(5 * 1024 * 1024 + 1))).toThrow("5 MiB");
  });
  it("enforces nonempty UUID bindings and unique case ids", () => {
    expect(traceRunRequest([{ caseId: id, traceId: id }]).bindings).toHaveLength(1);
    expect(() => traceRunRequest([])).toThrow();
    expect(() => traceRunRequest([{ caseId: "", traceId: id }])).toThrow();
    expect(() =>
      traceRunRequest([
        { caseId: id, traceId: id },
        { caseId: id, traceId: id },
      ]),
    ).toThrow("only once");
  });
});
