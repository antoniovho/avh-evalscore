import { createFileRoute, Link } from "@tanstack/react-router";
import { useState } from "react";
import {
  useCompareEvaluationRun,
  useGetEvaluationRun,
  useListEvaluationRuns,
} from "../api/generated/client";
import { DataState } from "../components/data-state";
import { Pager } from "../components/pager";
import { ComparisonView } from "../features/comparisons/comparison-view";
export const Route = createFileRoute("/runs/$runId_/compare")({ component: CompareRun });
function CompareRun() {
  const { runId } = Route.useParams();
  return <CompareWorkspace key={runId} runId={runId} />;
}
function CompareWorkspace({ runId }: { runId: string }) {
  const run = useGetEvaluationRun(runId);
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState("");
  const [baseline, setBaseline] = useState<string | undefined>();
  const candidates = useListEvaluationRuns(
    run.data?.evaluationId ?? "",
    { offset, limit: 10, status: "COMPLETED" },
    { query: { enabled: !!run.data } },
  );
  const comparison = useCompareEvaluationRun(
    runId,
    { baselineRunId: baseline || undefined },
    {
      query: { enabled: baseline !== undefined && run.data?.status === "COMPLETED", retry: false },
    },
  );
  return (
    <>
      <Link to="/runs/$runId" params={{ runId }} className="text-link">
        ← Candidate run
      </Link>
      <div className="page-heading">
        <div>
          <span className="eyebrow">REGRESSIONS & QUALITY GATES</span>
          <h1>Compare runs</h1>
          <p>
            Choose a completed baseline from the same evaluation, or use its configured baseline.
          </p>
        </div>
      </div>
      <DataState pending={run.isPending} error={run.error} retry={() => void run.refetch()} />
      {run.data && run.data.status !== "COMPLETED" && (
        <p role="status">Comparison requires a completed candidate run.</p>
      )}
      {run.data?.status === "COMPLETED" && (
        <>
          <form
            className="panel editor-form"
            onSubmit={(event) => {
              event.preventDefault();
              if (baseline === selected) void comparison.refetch();
              else setBaseline(selected);
            }}
          >
            <label>
              Baseline run
              <select
                aria-label="Baseline run"
                value={selected}
                onChange={(event) => setSelected(event.target.value)}
              >
                <option value="">Configured evaluation baseline</option>
                {selected && !candidates.data?.data.some((item) => item.id === selected) && (
                  <option value={selected}>{selected.slice(0, 8)}</option>
                )}
                {candidates.data?.data
                  .filter((item) => item.id !== runId)
                  .map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.id.slice(0, 8)} · {new Date(item.createdAt).toLocaleString()}
                    </option>
                  ))}
              </select>
            </label>
            <DataState
              pending={candidates.isPending}
              error={candidates.error}
              retry={() => void candidates.refetch()}
            />
            <Pager
              offset={offset}
              total={candidates.data?.pagination.total ?? 0}
              busy={candidates.isFetching}
              onChange={setOffset}
            />
            <button type="submit" className="button primary" disabled={comparison.isFetching}>
              Compare
            </button>
          </form>
          {baseline !== undefined && (
            <DataState
              pending={comparison.isPending}
              error={comparison.error}
              retry={() => void comparison.refetch()}
            />
          )}
          {comparison.data && !comparison.isError && (
            <ComparisonView key={comparison.data.baselineRunId} data={comparison.data} />
          )}
        </>
      )}
    </>
  );
}
