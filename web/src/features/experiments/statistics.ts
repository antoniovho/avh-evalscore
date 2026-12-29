import type { EvaluationResult, LeaderboardEntry } from "../../api/generated/models";
import { CreateExperimentBody } from "../../api/generated/schemas";

export function parseExperiment(value: unknown) {
  const request = CreateExperimentBody.parse(value);
  const names = request.variants.map((variant) => variant.name);
  if (new Set(names).size !== names.length) throw new Error("Variant names must be unique.");
  if (!names.includes(request.baselineVariant)) throw new Error("Choose a baseline variant.");
  return request;
}

export function delta(value: number | null | undefined) {
  return value == null ? "—" : `${(value > 0 ? "+" : "") + (value * 100).toFixed(1)} pp`;
}

export function paretoPoints(entries: LeaderboardEntry[]) {
  return entries.flatMap((entry) =>
    entry.score && entry.meanCostUsd != null && entry.latencyMs
      ? [
          {
            variant: entry.variant,
            quality: entry.score.mean * 100,
            cost: entry.meanCostUsd,
            latency: entry.latencyMs.p50,
            pareto: entry.pareto,
          },
        ]
      : [],
  );
}

export interface CaseCell {
  score: number | null;
  attempts: number;
  errors: number;
}
export function caseScores(results: EvaluationResult[]): Map<string, CaseCell> {
  const groups = new Map<
    string,
    { sum: number; scored: number; attempts: number; errors: number }
  >();
  for (const result of results) {
    const cell = groups.get(result.caseId) ?? { sum: 0, scored: 0, attempts: 0, errors: 0 };
    cell.attempts++;
    if (result.status === "ERROR") cell.errors++;
    else if (result.score != null) {
      cell.sum += result.score;
      cell.scored++;
    }
    groups.set(result.caseId, cell);
  }
  return new Map(
    [...groups].map(([id, cell]) => [
      id,
      {
        score: cell.scored ? cell.sum / cell.scored : null,
        attempts: cell.attempts,
        errors: cell.errors,
      },
    ]),
  );
}
