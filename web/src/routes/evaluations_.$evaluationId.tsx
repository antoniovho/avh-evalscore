import { useMutation, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import {
  deleteEvaluationBaseline,
  scheduleEvaluationRun,
  updateEvaluation,
  useGetEvaluation,
  useGetEvaluationBaseline,
} from "../api/generated/client";
import { ApiError } from "../api/transport";
import { DataState } from "../components/data-state";
import { CasesPanel } from "../features/evaluations/cases-panel";
import { EvaluationForm } from "../features/evaluations/evaluation-form";
import { RunHistory } from "../features/evaluations/run-history";
import { explainError } from "../features/evaluations/validation";

export const Route = createFileRoute("/evaluations_/$evaluationId")({
  component: EvaluationDetail,
});
function EvaluationDetail() {
  const { evaluationId } = Route.useParams();
  return <EvaluationWorkspace key={evaluationId} evaluationId={evaluationId} />;
}
function EvaluationWorkspace({ evaluationId }: { evaluationId: string }) {
  const query = useGetEvaluation(evaluationId);
  const baseline = useGetEvaluationBaseline(evaluationId, { query: { retry: false } });
  // A refetch returning 404 retains the previous successful data in Query's cache.
  const configuredBaseline = baseline.isError ? undefined : baseline.data;
  const [tab, setTab] = useState<"cases" | "runs" | "definition">("cases");
  const client = useQueryClient();
  const navigate = useNavigate();
  const action = useMutation({ mutationFn: (operation: () => Promise<void>) => operation() });
  if (!query.data)
    return (
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
    );
  const evaluation = query.data;
  return (
    <>
      <Link to="/evaluations" className="text-link">
        ← All evaluations
      </Link>
      <div className="page-heading">
        <div>
          <span className="eyebrow">EVALUATION SUITE</span>
          <h1>{evaluation.name}</h1>
          <p>{evaluation.description || evaluation.id}</p>
        </div>
        <Link
          className="button"
          to="/evaluations/$evaluationId/calibration"
          params={{ evaluationId }}
        >
          Evaluation calibration
        </Link>
        <button
          type="button"
          className="button primary"
          disabled={action.isPending}
          onClick={() =>
            action.mutate(async () => {
              const run = await scheduleEvaluationRun(evaluationId);
              await navigate({ to: "/runs/$runId", params: { runId: run.id } });
            })
          }
        >
          Run evaluation
        </button>
      </div>
      {action.error && (
        <p role="alert" className="form-error">
          {explainError(action.error)}
        </p>
      )}
      <div className="baseline-bar">
        <span>
          Baseline:{" "}
          {configuredBaseline ? (
            <Link to="/runs/$runId" params={{ runId: configuredBaseline.runId }}>
              {configuredBaseline.runId.slice(0, 8)}
            </Link>
          ) : baseline.isPending ? (
            "Loading…"
          ) : baseline.error instanceof ApiError && baseline.error.status === 404 ? (
            "Not configured"
          ) : (
            "Unavailable"
          )}
        </span>
        {configuredBaseline && (
          <button
            type="button"
            className="button"
            disabled={action.isPending}
            onClick={() =>
              action.mutate(async () => {
                await deleteEvaluationBaseline(evaluationId);
                await client.invalidateQueries({
                  queryKey: [`/v1/evaluations/${evaluationId}/baseline`],
                });
              })
            }
          >
            Clear baseline
          </button>
        )}
      </div>
      <fieldset className="tabs" aria-label="Evaluation sections">
        {(["cases", "runs", "definition"] as const).map((item) => (
          <button type="button" key={item} aria-pressed={tab === item} onClick={() => setTab(item)}>
            {item === "definition" ? "Definition & scorecard" : item === "cases" ? "Cases" : "Runs"}
          </button>
        ))}
      </fieldset>
      {tab === "cases" && <CasesPanel evaluationId={evaluationId} />}{" "}
      {tab === "runs" && (
        <RunHistory evaluationId={evaluationId} baselineId={configuredBaseline?.runId} />
      )}{" "}
      {tab === "definition" && (
        <EvaluationForm
          initial={evaluation}
          onSave={async (request) => {
            await updateEvaluation(evaluationId, request);
            await client.invalidateQueries({ queryKey: [`/v1/evaluations/${evaluationId}`] });
            await client.invalidateQueries({ queryKey: ["/v1/evaluations"] });
            setTab("cases");
          }}
        />
      )}
    </>
  );
}
