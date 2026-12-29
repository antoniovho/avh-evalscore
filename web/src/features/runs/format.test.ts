import { expect, it } from "vitest";
import type { EvaluationResult, TraceStep } from "../../api/generated/models";
import { isActive, money, percent, reportedCost, traceTiming } from "./format";

it("keeps unknown scores and costs distinct from zero", () => {
  expect(percent(null)).toBe("—");
  expect(percent(0)).toBe("0.0%");
  expect(money(undefined)).toBe("Unknown");
  expect(money(0)).toBe("$0.00000");
  expect(reportedCost(undefined)).toBeNull();
  expect(
    reportedCost([
      { usage: { target: { costUsd: null }, judge: { costUsd: 0 } } },
    ] as EvaluationResult[]),
  ).toBeNull();
  expect(
    reportedCost([
      { usage: { target: { costUsd: 0.1 }, judge: { costUsd: 0.2 } } },
    ] as EvaluationResult[]),
  ).toBeCloseTo(0.3);
});
it("polls active lifecycle states only", () => {
  expect(isActive("CREATED")).toBe(true);
  expect(isActive("RUNNING")).toBe(true);
  for (const status of ["COMPLETED", "FAILED", "CANCELLED"]) expect(isActive(status)).toBe(false);
});
it("handles empty, invalid and simultaneous trace times without division by zero", () => {
  expect(traceTiming([])).toEqual({ start: 0, duration: 1 });
  expect(
    traceTiming([{ startedAt: "invalid", finishedAt: "invalid" }] as TraceStep[]).duration,
  ).toBe(1);
  expect(
    traceTiming([
      { startedAt: "2026-01-01T00:00:00Z", finishedAt: "2026-01-01T00:00:00Z" },
    ] as TraceStep[]).duration,
  ).toBe(1);
});
