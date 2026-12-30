import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { createPromptOptimization, useListPromptOptimizations } from "../api/generated/client";
import { DataState } from "../components/data-state";
export const Route = createFileRoute("/prompt-optimizations")({ component: PromptOptimizations });
function PromptOptimizations() {
  const [sourceRunId, setSourceRunId] = useState("");
  const [metricIds, setMetricIds] = useState("answer-relevancy");
  const [error, setError] = useState("");
  const query = useListPromptOptimizations(
    { limit: 20, order: "DESC" },
    { query: { refetchInterval: 3000 } },
  );
  const start = async () => {
    try {
      setError("");
      await createPromptOptimization({
        sourceRunId,
        metricIds: metricIds
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean),
        iterations: 3,
        maxCandidates: 3,
      });
      await query.refetch();
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Could not start optimization");
    }
  };
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">GEPA WORKSPACE</span>
          <h1>Prompt optimizations</h1>
          <p>Run an optimizer from a completed source run and inspect immutable candidates.</p>
        </div>
      </div>
      <section className="panel editor-form">
        <h2>Start optimization</h2>
        <label>
          Completed source run ID
          <input
            required
            value={sourceRunId}
            onChange={(event) => setSourceRunId(event.target.value)}
            placeholder="UUID"
          />
        </label>
        <label>
          Metric IDs
          <input value={metricIds} onChange={(event) => setMetricIds(event.target.value)} />
        </label>
        {error && (
          <p role="alert" className="form-error">
            {error}
          </p>
        )}
        <button
          type="button"
          className="button primary"
          disabled={!sourceRunId}
          onClick={() => void start()}
        >
          Start optimizer
        </button>
        <p className="muted">
          The backend validates that the source run is completed and has a LOCAL prompt snapshot.
          Costs and provider execution stay on the backend.
        </p>
      </section>
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {query.data && (
        <section className="panel">
          <h2>Jobs</h2>
          <div className="table-scroll">
            <table>
              <caption className="sr-only">Optimization jobs</caption>
              <thead>
                <tr>
                  <th>Status</th>
                  <th>Algorithm</th>
                  <th>Source run</th>
                  <th>Candidates</th>
                  <th>Updated</th>
                </tr>
              </thead>
              <tbody>
                {query.data.data.map((job) => (
                  <tr key={job.id}>
                    <td>
                      {job.status}
                      {job.error && <small>{job.error}</small>}
                    </td>
                    <td>{job.algorithm}</td>
                    <td>{job.sourceRunId.slice(0, 8)}</td>
                    <td>{job.candidates.length}</td>
                    <td>{new Date(job.updatedAt).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}
