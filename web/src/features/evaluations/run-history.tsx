import { Link } from "@tanstack/react-router";
import { useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useListEvaluationRuns } from "../../api/generated/client";
import { DataState } from "../../components/data-state";
import { Pager } from "../../components/pager";

export function RunHistory({
  evaluationId,
  baselineId,
}: {
  evaluationId: string;
  baselineId?: string;
}) {
  const [offset, setOffset] = useState(0);
  const query = useListEvaluationRuns(
    evaluationId,
    { offset, limit: 10 },
    { query: { refetchInterval: 5000 } },
  );
  const trend = query.data?.data
    .filter((run) => run.status === "COMPLETED" && run.summary?.total)
    .map((run) => ({
      run: run.id.slice(0, 8),
      passRate: run.summary ? (100 * run.summary.passed) / run.summary.total : null,
    }))
    .reverse();
  return (
    <section className="panel">
      <div className="panel-heading">
        <h2>Run history</h2>
        <span className="muted">Updates every 5 seconds</span>
      </div>
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {!!trend?.length && (
        <div
          className="trend-chart"
          role="img"
          aria-label="Pass rate trend for completed runs on this page"
        >
          <p className="muted">Pass rate · completed runs on this page (%)</p>
          <ResponsiveContainer width="100%" height={170}>
            <LineChart data={trend}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="run" />
              <YAxis domain={[0, 100]} />
              <Tooltip />
              <Line type="linear" dataKey="passRate" stroke="#638c3c" connectNulls={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
      {query.data && (
        <>
          <div className="table-scroll">
            <table>
              <caption className="sr-only">Run history</caption>
              <thead>
                <tr>
                  <th>Run</th>
                  <th>Status</th>
                  <th>Passed / failed / errors</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {query.data.data.map((run) => (
                  <tr key={run.id}>
                    <td>
                      <Link className="text-link" to="/runs/$runId" params={{ runId: run.id }}>
                        {run.id.slice(0, 8)}
                      </Link>
                      {baselineId === run.id && <span className="badge">Baseline</span>}
                    </td>
                    <td>
                      <span className={`status status-${run.status.toLowerCase()}`}>
                        {run.status}
                      </span>
                    </td>
                    <td>
                      {run.summary
                        ? `${run.summary.passed} / ${run.summary.failed} / ${run.summary.errored}`
                        : "Pending"}
                    </td>
                    <td>{new Date(run.createdAt).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!query.data.data.length && <div className="data-state">No runs yet.</div>}
          <Pager
            offset={offset}
            total={query.data.pagination.total}
            busy={query.isFetching}
            onChange={setOffset}
          />
        </>
      )}
    </section>
  );
}
