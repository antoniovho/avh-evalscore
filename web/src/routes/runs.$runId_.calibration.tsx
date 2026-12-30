import { createFileRoute, Link } from "@tanstack/react-router";
import { useGetEvaluationRunCalibration } from "../api/generated/client";
import { DataState } from "../components/data-state";
import { Calibration } from "../features/reliability/calibration";

export const Route = createFileRoute("/runs/$runId_/calibration")({ component: RunCalibration });
function RunCalibration() {
  const { runId } = Route.useParams();
  const query = useGetEvaluationRunCalibration(runId, { query: { retry: false } });
  return (
    <>
      <Link className="text-link" to="/runs/$runId" params={{ runId }}>
        ← Run results and annotations
      </Link>
      <div className="page-heading">
        <div>
          <h1>Run calibration</h1>
          <p>Current human annotations for run {runId}.</p>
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
      {query.data && !query.isError && <Calibration metrics={query.data.metrics} />}
    </>
  );
}
