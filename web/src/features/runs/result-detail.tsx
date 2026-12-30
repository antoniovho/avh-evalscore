import { useState } from "react";
import { useGetEvaluationCase, useGetEvaluationRunResultTrace } from "../../api/generated/client";
import type { EvaluationResult } from "../../api/generated/models";
import { DataState } from "../../components/data-state";
import { Drawer } from "../../components/drawer";
import { AnnotationEditor } from "../reliability/annotation-editor";
import { money, percent } from "./format";
import { TraceView } from "./trace-view";

export function ResultDetail({
  result,
  runId,
  evaluationId,
  onClose,
  canAnnotate = false,
}: {
  result: EvaluationResult;
  runId: string;
  evaluationId: string;
  onClose: () => void;
  canAnnotate?: boolean;
}) {
  const [annotationMetric, setAnnotationMetric] = useState<string | null>(null);
  const evidence = useGetEvaluationRunResultTrace(runId, result.id);
  const caseQuery = useGetEvaluationCase(evaluationId, result.caseId);
  const decisions = result.metricScores.flatMap((metric) =>
    (metric.decisionAudit ?? []).map((audit) => ({ ...audit, metricId: metric.metricId })),
  );
  return (
    <Drawer title={`Attempt ${result.attempt} · ${result.status}`} onClose={onClose}>
      <p className="notice">
        Case {result.caseId} · Score {percent(result.score)}
      </p>
      {result.errorMessage && (
        <p role="alert" className="form-error">
          {result.errorCode}: {result.errorMessage}
        </p>
      )}
      <div className="output-comparison">
        <section>
          <h3>Expected output</h3>
          <p className="muted">Current case definition; it may have changed since this run.</p>
          <DataState
            pending={caseQuery.isPending}
            error={caseQuery.error}
            retry={() => void caseQuery.refetch()}
          />
          {caseQuery.data && (
            <pre>{caseQuery.data.expectedOutput ?? "No expected output configured"}</pre>
          )}
        </section>
        <section>
          <h3>Actual output</h3>
          <pre>{evidence.data?.output ?? result.output ?? "No output recorded"}</pre>
          {(evidence.data ? evidence.data.outputTruncated : result.outputTruncated) && (
            <p className="notice">
              This output is truncated.{" "}
              {evidence.data
                ? "The storage limit was reached."
                : "Loading complete persisted evidence…"}
            </p>
          )}
        </section>
      </div>
      <h3>Metric scores</h3>
      {result.metricScores.map((metric) => (
        <section key={metric.metricId} className="metric-result">
          <h4>
            {metric.metricId}{" "}
            <span className={`status status-${metric.status.toLowerCase()}`}>{metric.status}</span>
          </h4>
          <p>
            Score: {percent(metric.score)} · Judge cost: {money(metric.judgeCostUsd)}
          </p>
          <p>{metric.reasoning ?? metric.errorMessage ?? "No reasoning available"}</p>
          {canAnnotate && (
            <button
              type="button"
              className="button"
              onClick={() =>
                setAnnotationMetric(annotationMetric === metric.metricId ? null : metric.metricId)
              }
            >
              Annotate {metric.metricId}
            </button>
          )}
          {canAnnotate && annotationMetric === metric.metricId && (
            <>
              <p className="muted">
                {metric.status === "ERROR"
                  ? "This judge metric has no score and will be excluded from calibration."
                  : "Review the evidence before recording your assessment."}
              </p>
              <AnnotationEditor
                key={`${result.id}-${metric.metricId}`}
                runId={runId}
                resultId={result.id}
                metricId={metric.metricId}
                evaluationId={evaluationId}
              />
            </>
          )}
        </section>
      ))}
      {!canAnnotate && <p className="muted">Human annotations require a COMPLETED run.</p>}
      {result.trajectory && (
        <details>
          <summary>Trajectory checks</summary>
          <pre>{JSON.stringify(result.trajectory, null, 2)}</pre>
        </details>
      )}
      {result.efficiency && (
        <details>
          <summary>Efficiency</summary>
          <pre>{JSON.stringify(result.efficiency, null, 2)}</pre>
        </details>
      )}
      <h3>Target trace & decision audit</h3>
      <DataState
        pending={evidence.isPending}
        error={evidence.error}
        retry={() => void evidence.refetch()}
      />
      {evidence.data && (
        <>
          <TraceView trace={evidence.data.trace} decisions={decisions} />
          {evidence.data.metricTraces?.map((metric) => (
            <section key={metric.metricId}>
              <h3>Judge trace · {metric.metricId}</h3>
              <TraceView trace={metric.trace} />
            </section>
          ))}
          <details>
            <summary>Complete persisted evidence (JSON)</summary>
            <pre>{JSON.stringify(evidence.data, null, 2)}</pre>
          </details>
        </>
      )}
    </Drawer>
  );
}
