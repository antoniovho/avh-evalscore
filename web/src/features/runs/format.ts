import type { EvaluationResult, TraceStep } from "../../api/generated/models";

export const percent = (value: number | null | undefined) =>
  value == null ? "—" : `${(100 * value).toFixed(1)}%`;
export const money = (value: number | null | undefined) =>
  value == null ? "Unknown" : `$${value.toFixed(5)}`;
export const isActive = (status: string) => status === "CREATED" || status === "RUNNING";

export function reportedCost(results: EvaluationResult[] | undefined): number | null {
  if (!results?.length) return null;
  let total = 0;
  for (const result of results) {
    const target = result.usage?.target.costUsd;
    const judge = result.usage?.judge.costUsd;
    if (target == null || judge == null) return null;
    total += target + judge;
  }
  return total;
}

export function traceTiming(steps: TraceStep[]) {
  const valid = steps.filter(
    (step) =>
      Number.isFinite(Date.parse(step.startedAt)) && Number.isFinite(Date.parse(step.finishedAt)),
  );
  const start = valid.length ? Math.min(...valid.map((step) => Date.parse(step.startedAt))) : 0;
  const end = valid.length ? Math.max(...valid.map((step) => Date.parse(step.finishedAt))) : start;
  return { start, duration: Math.max(1, end - start) };
}
