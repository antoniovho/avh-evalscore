import { useMutation, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import {
  cancelEvaluationRun,
  setEvaluationBaseline,
  useGetEvaluationRun,
  useGetEvaluationRunReliability,
  useListEvaluationRunResults,
} from "../api/generated/client";
import type { EvaluationResult, EvaluationResultStatus } from "../api/generated/models";
import { DataState } from "../components/data-state";
import { Pager } from "../components/pager";
import { explainError } from "../features/evaluations/validation";
import { isActive, money, percent, reportedCost } from "../features/runs/format";
import { ResultDetail } from "../features/runs/result-detail";
import { ResultsTable } from "../features/runs/results-table";

export const Route = createFileRoute("/runs/$runId")({ component: RunDetail });
function RunDetail() {
  const { runId } = Route.useParams();
  return <RunWorkspace key={runId} runId={runId} />;
}
function RunWorkspace({ runId }: { runId: string }) {
  const [offset, setOffset] = useState(0);
  const [status, setStatus] = useState<EvaluationResultStatus | "">("");
  const [selected, setSelected] = useState<EvaluationResult | null>(null);
  const [k, setK] = useState(1);
  const [notice, setNotice] = useState("");
  const query = useGetEvaluationRun(runId, {
    query: {
      refetchInterval: (state) =>
        state.state.data && isActive(state.state.data.status) ? 2000 : false,
    },
  });
  const active = query.data ? isActive(query.data.status) : false;
  const results = useListEvaluationRunResults(
    runId,
    { offset, limit: 20, ...(status ? { status } : {}) },
    { query: { enabled: !!query.data, refetchInterval: active ? 2000 : false } },
  );
  const reliability = useGetEvaluationRunReliability(
    runId,
    { k },
    { query: { enabled: query.data?.status === "COMPLETED", retry: false } },
  );
  const action = useMutation({ mutationFn: (operation: () => Promise<void>) => operation() });
  const client = useQueryClient();
  const runStatus = query.data?.status;
  useEffect(() => {
    if (runStatus && !isActive(runStatus))
      void client.invalidateQueries({ queryKey: [`/v1/evaluation-runs/${runId}/results`] });
  }, [client, runId, runStatus]);
  if (!query.data)
    return (
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
    );
  const run = query.data;
  const summary = run.summary;
  return (
    <>
      <Link
        className="text-link"
        to="/evaluations/$evaluationId"
        params={{ evaluationId: run.evaluationId }}
      >
        ← {run.snapshot.name}
      </Link>
      <div className="page-heading">
        <div>
          <span className="eyebrow">EVALUATION RUN</span>
          <h1>Run {run.id.slice(0, 8)}</h1>
          {run.executionMode === "IMPORTED" && (
            <p className="notice">
              IMPORTED · External evidence evaluated without invoking the target.
            </p>
          )}
          <p>
            <span className={`status status-${run.status.toLowerCase()}`}>{run.status}</span> ·{" "}
            {new Date(run.createdAt).toLocaleString()}
          </p>
        </div>
        <div className="actions">
          {run.status === "COMPLETED" && (
            <Link to="/runs/$runId/calibration" params={{ runId }} className="button">
              Run calibration
            </Link>
          )}
          {active && (
            <button
              type="button"
              className="button"
              disabled={action.isPending}
              onClick={() => {
                if (window.confirm("Cancel this run? Completed attempts will remain available."))
                  action.mutate(async () => {
                    await cancelEvaluationRun(runId);
                    await query.refetch();
                  });
              }}
            >
              Cancel run
            </button>
          )}
          {run.status === "COMPLETED" && (
            <Link to="/runs/$runId/compare" params={{ runId }} className="button">
              Compare run
            </Link>
          )}
          {run.status === "COMPLETED" && (
            <button
              type="button"
              className="button"
              disabled={action.isPending}
              onClick={() =>
                action.mutate(async () => {
                  await setEvaluationBaseline(run.evaluationId, { runId });
                  await client.invalidateQueries({
                    queryKey: [`/v1/evaluations/${run.evaluationId}/baseline`],
                  });
                  setNotice("This run is now the evaluation baseline.");
                })
              }
            >
              Set as baseline
            </button>
          )}
        </div>
      </div>
      {run.executionMode === "IMPORTED" && run.traceBindings && (
        <details className="panel editor-form">
          <summary>Imported evidence bindings</summary>
          {run.traceBindings.map((binding) => (
            <p key={binding.caseId}>
              Case {binding.caseId} →{" "}
              <Link to="/traces/$traceId" params={{ traceId: binding.traceId }}>
                Snapshot {binding.traceId}
              </Link>
            </p>
          ))}
        </details>
      )}
      {notice && (
        <p className="notice" role="status">
          {notice}
        </p>
      )}
      {action.error && (
        <p className="form-error" role="alert">
          {explainError(action.error)}
        </p>
      )}
      {run.error && (
        <p className="form-error" role="alert">
          {run.error}
        </p>
      )}
      <section className="stats-grid" aria-label="Run summary">
        <article className="stat-card">
          <span>Pass rate</span>
          <strong>{summary?.total ? percent(summary.passed / summary.total) : "—"}</strong>
          <small>ERROR attempts count as unsuccessful</small>
        </article>
        <article className="stat-card">
          <span>Passed / failed / errors</span>
          <strong>
            {summary ? `${summary.passed} / ${summary.failed} / ${summary.errored}` : "—"}
          </strong>
          <small>{summary?.total ?? 0} processed attempts</small>
        </article>
        <article className="stat-card">
          <span>Reported total cost</span>
          <strong>{money(reportedCost(run.results))}</strong>
          <small>Unknown when any usage cost is missing</small>
        </article>
        <article className="stat-card">
          <span>Elapsed time</span>
          <strong>
            {run.startedAt && run.finishedAt
              ? `${((Date.parse(run.finishedAt) - Date.parse(run.startedAt)) / 1000).toFixed(1)} s`
              : active
                ? "In progress"
                : "—"}
          </strong>
          <small>Run lifecycle duration</small>
        </article>
      </section>
      {run.status === "COMPLETED" && (
        <section className="panel reliability">
          <label>
            Reliability sample k
            <input
              aria-label="Reliability sample k"
              type="number"
              min="1"
              max={run.snapshot.repetitions}
              value={k}
              onChange={(event) => {
                const next = event.target.valueAsNumber;
                if (Number.isInteger(next) && next >= 1 && next <= run.snapshot.repetitions)
                  setK(next);
              }}
            />
          </label>
          {reliability.data && (
            <p>
              pass@{k}: <strong>{percent(reliability.data.passAtK)}</strong> · pass^{k}:{" "}
              <strong>{percent(reliability.data.passHatK)}</strong>
            </p>
          )}
          <DataState
            pending={reliability.isPending}
            error={reliability.error}
            retry={() => void reliability.refetch()}
          />
        </section>
      )}
      <section className="panel">
        <div className="panel-heading">
          <h2>Results</h2>
          <label>
            Status
            <select
              aria-label="Status"
              value={status}
              onChange={(event) => {
                setStatus(event.target.value as EvaluationResultStatus | "");
                setOffset(0);
              }}
            >
              <option value="">All statuses</option>
              <option>PASSED</option>
              <option>FAILED</option>
              <option>ERROR</option>
            </select>
          </label>
        </div>
        <DataState
          pending={results.isPending}
          error={results.error}
          retry={() => void results.refetch()}
        />
        {results.data && (
          <>
            <ResultsTable results={results.data.data} onSelect={setSelected} />
            <Pager
              offset={offset}
              total={results.data.pagination.total}
              limit={20}
              busy={results.isFetching}
              onChange={setOffset}
            />
          </>
        )}
      </section>
      <details className="snapshot">
        <summary>Immutable evaluation and prompt snapshot</summary>
        <pre>
          {JSON.stringify(
            {
              evaluation: run.snapshot,
              prompt: run.promptSnapshot,
              executionMode: run.executionMode,
            },
            null,
            2,
          )}
        </pre>
      </details>
      {selected && (
        <ResultDetail
          key={selected.id}
          canAnnotate={run.status === "COMPLETED"}
          result={selected}
          runId={runId}
          evaluationId={run.evaluationId}
          onClose={() => setSelected(null)}
        />
      )}
    </>
  );
}
