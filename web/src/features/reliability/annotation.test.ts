import { describe, expect, it } from "vitest";
import { annotationRequest } from "./annotation";

describe("human annotation semantics", () => {
  it("preserves explicit failure and zero independently", () => {
    expect(annotationRequest("fail", "0", "review")).toEqual({
      passed: false,
      score: 0,
      comment: "review",
    });
  });
  it("does not infer a label from a score", () => {
    expect(annotationRequest("", "1", "")).toEqual({ passed: null, score: 1, comment: null });
    expect(annotationRequest("pass", "", "")).toEqual({ passed: true, score: null, comment: null });
  });
  it.each(["-0.1", "1.1", "NaN", "Infinity"])("rejects invalid score %s", (score) => {
    expect(() => annotationRequest("pass", score, "")).toThrow("between 0 and 1");
  });
  it("rejects comment-only annotations and excessive comments", () => {
    expect(() => annotationRequest("", " ", "review")).toThrow("label or enter a score");
    expect(() => annotationRequest("pass", "", "x".repeat(4001))).toThrow("4000");
  });
});
