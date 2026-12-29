import type { DecisionAuditEntry, EvaluationTrace } from "../../api/generated/models";
import { money, traceTiming } from "./format";

export function TraceView({
  trace,
  decisions = [],
}: {
  trace?: EvaluationTrace;
  decisions?: (DecisionAuditEntry & { metricId: string })[];
}) {
  if (!trace?.steps.length) return <p className="notice">No trace evidence is available.</p>;
  const timing = traceTiming(trace.steps);
  return (
    <div className="trace-list">
      {trace.steps.map((step, index) => {
        const duration = Math.max(0, Date.parse(step.finishedAt) - Date.parse(step.startedAt));
        const left = Math.max(
          0,
          (100 * (Date.parse(step.startedAt) - timing.start)) / timing.duration,
        );
        const width = Math.max(0.5, (100 * duration) / timing.duration);
        const audits = decisions.filter((decision) => decision.stepId === step.id);
        return (
          <details
            key={step.id ?? `${step.kind}-${step.startedAt}-${index}`}
            className="trace-step"
          >
            <summary>
              <span className="badge">{step.kind}</span>{" "}
              {step.name || step.id || `Step ${index + 1}`}{" "}
              <span className="muted">
                {Number.isFinite(duration) ? `${duration} ms` : "Timing unavailable"} ·{" "}
                {step.status ?? "Recorded"}
              </span>
              <svg
                className="waterfall"
                viewBox="0 0 100 8"
                preserveAspectRatio="none"
                aria-hidden="true"
              >
                <rect
                  x={Number.isFinite(left) ? left : 0}
                  width={Number.isFinite(width) ? width : 0}
                  y="1"
                  height="6"
                  rx="1"
                />
              </svg>
              {audits.map((audit) => (
                <span className="badge" key={`${audit.metricId}-${audit.stepId}`}>
                  {audit.verdict}
                </span>
              ))}
            </summary>
            <div className="trace-body">
              <p>
                Tokens: {step.usage?.totalTokens ?? "Unknown"} · Cost: {money(step.costUsd)} · TTFT:{" "}
                {step.ttftMs == null ? "Unknown" : `${step.ttftMs} ms`}
              </p>
              {step.parentId && <p>Parent step: {step.parentId}</p>}
              {step.truncated && <p role="status">Evidence was truncated by the storage limit.</p>}
              {step.error && <p className="form-error">{step.error}</p>}
              <h4>Input</h4>
              <pre>{step.input ?? "Not recorded"}</pre>
              <h4>Output</h4>
              <pre>{step.output ?? "Not recorded"}</pre>
              {audits.map((audit) => (
                <article className="audit-entry" key={`${audit.metricId}-${audit.stepId}`}>
                  <h4>Decision: {audit.verdict}</h4>
                  <p>{audit.reason}</p>
                  <p>Available tools: {audit.availableTools.join(", ") || "None"}</p>
                  <p>Chosen action: {audit.chosenAction}</p>
                  {audit.betterAlternative && <p>Better alternative: {audit.betterAlternative}</p>}
                </article>
              ))}
              {step.toolCalls && (
                <>
                  <h4>Tool calls</h4>
                  <pre>{JSON.stringify(step.toolCalls, null, 2)}</pre>
                </>
              )}
              {step.metadata && (
                <>
                  <h4>Metadata</h4>
                  <pre>{JSON.stringify(step.metadata, null, 2)}</pre>
                </>
              )}
            </div>
          </details>
        );
      })}
    </div>
  );
}
