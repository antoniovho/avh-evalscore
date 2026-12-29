import type {
  CreateEvaluationCaseRequest,
  CreateEvaluationRequest,
  MetricDefinition,
} from "../../api/generated/models";
import { CreateEvaluationBody, CreateEvaluationCaseBody } from "../../api/generated/schemas";

export function parseEvaluation(
  value: unknown,
  catalog: MetricDefinition[],
): CreateEvaluationRequest {
  const result = CreateEvaluationBody.parse(value);
  const identifiers = new Set<string>();
  for (const metric of result.scorecard.metrics) {
    if (identifiers.has(metric.id))
      throw new Error(`Metric identifier "${metric.id}" is duplicated.`);
    identifiers.add(metric.id);
    const definition = catalog.find((item) => item.kind === metric.kind);
    if (!definition) throw new Error(`Metric ${metric.kind} is not available in the catalog.`);
    if (definition.requiresJudge && !result.scorecard.judge)
      throw new Error(`${definition.name} requires a judge profile and model.`);
    for (const parameter of definition.parameters) {
      const current = metric.params[parameter.name];
      if (current === undefined) {
        if (parameter.isRequired)
          throw new Error(`${definition.name}: ${parameter.name} is required.`);
        continue;
      }
      const valid =
        parameter.type === "ARRAY"
          ? Array.isArray(current)
          : parameter.type === "OBJECT"
            ? current !== null && typeof current === "object" && !Array.isArray(current)
            : typeof current === parameter.type.toLowerCase();
      if (!valid)
        throw new Error(
          `${definition.name}: ${parameter.name} must be ${parameter.type.toLowerCase()}.`,
        );
    }
  }
  return result;
}

export function parseCase(value: unknown): CreateEvaluationCaseRequest {
  return CreateEvaluationCaseBody.parse(value);
}

export function validateJsonl(content: string): number {
  if (new Blob([content]).size > 5 * 1024 * 1024)
    throw new Error("The import exceeds 5 MiB. Split it into smaller files.");
  const lines = content.split(/\r?\n/).filter((line) => line.trim());
  if (!lines.length || lines.length > 1000)
    throw new Error("Import between 1 and 1,000 cases at a time.");
  lines.forEach((line, index) => {
    try {
      parseCase(JSON.parse(line));
    } catch {
      throw new Error(
        `Invalid case on non-empty line ${index + 1}. Check its JSON and required fields.`,
      );
    }
  });
  return lines.length;
}

export function explainError(error: unknown): string {
  if (error && typeof error === "object" && "issues" in error && Array.isArray(error.issues)) {
    return error.issues.map((issue) => `${issue.path.join(".")}: ${issue.message}`).join("; ");
  }
  return error instanceof Error ? error.message : "The operation failed. Please try again.";
}
