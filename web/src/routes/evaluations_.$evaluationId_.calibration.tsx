import { createFileRoute, Link } from "@tanstack/react-router";
import { useGetEvaluationCalibration } from "../api/generated/client";
import { DataState } from "../components/data-state";
import { Calibration } from "../features/reliability/calibration";

export const Route = createFileRoute("/evaluations_/$evaluationId_/calibration")({
  component: EvaluationCalibration,
});
function EvaluationCalibration() {
  const { evaluationId } = Route.useParams();
  const query = useGetEvaluationCalibration(evaluationId);
  return (
    <>
      <Link className="text-link" to="/evaluations/$evaluationId" params={{ evaluationId }}>
        ← Evaluation
      </Link>
      <div className="page-heading">
        <div>
          <h1>Evaluation calibration</h1>
          <p>
            Annotated completed runs with exactly the current scorecard. Incompatible historical
            runs are excluded.
          </p>
        </div>
        <button
          type="button"
          className="button"
          disabled={query.isFetching}
          onClick={() => void query.refetch()}
        >
          Refresh calibration
        </button>
      </div>
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {query.data && !query.isError && (
        <>
          <section className="panel editor-form">
            <h2>Evidence provenance</h2>
            <p>
              {query.data.runIds.length} compatible runs · {query.data.excludedRunIds.length}{" "}
              excluded runs
            </p>
            <details>
              <summary>Contributing runs</summary>
              {query.data.runIds.map((runId) => (
                <p key={runId}>
                  <Link to="/runs/$runId" params={{ runId }}>
                    {runId}
                  </Link>
                </p>
              ))}
            </details>
            <details>
              <summary>Excluded runs (status or scorecard incompatible)</summary>
              {query.data.excludedRunIds.map((runId) => (
                <p key={runId}>
                  <Link to="/runs/$runId" params={{ runId }}>
                    {runId}
                  </Link>
                </p>
              ))}
            </details>
          </section>
          <Calibration metrics={query.data.metrics} />
        </>
      )}
    </>
  );
}
