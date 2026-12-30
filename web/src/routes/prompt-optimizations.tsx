import { createFileRoute, Link } from "@tanstack/react-router";
import { useRef, useState } from "react";
import {
  createPromptOptimization,
  useGetEvaluationRun,
  useListPromptOptimizations,
} from "../api/generated/client";
import { DataState } from "../components/data-state";
import { Pager } from "../components/pager";
import { explainError } from "../features/evaluations/validation";
import { OptimizationDetail } from "../features/prompts/optimization-detail";
export const Route = createFileRoute("/prompt-optimizations")({ component: PromptOptimizations });
function PromptOptimizations() {
  const [sourceRunId, setSourceRunId] = useState("");
  const [metricIds, setMetricIds] = useState<string[]>([]);
  const [iterations, setIterations] = useState(3);
  const [maxCandidates, setMaxCandidates] = useState(3);
  const [randomSeed, setRandomSeed] = useState(42);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const busy = useRef(false);
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState("");
  const validId = /^[a-f\d]{8}(-[a-f\d]{4}){3}-[a-f\d]{12}$/i.test(sourceRunId);
  const source = useGetEvaluationRun(sourceRunId, { query: { enabled: validId } });
  const eligible =
    source.data?.status === "COMPLETED" && source.data.promptSnapshot?.source === "LOCAL";
  const query = useListPromptOptimizations(
    { offset, limit: 10, order: "DESC" },
    { query: { refetchInterval: 3000 } },
  );
  const start = async () => {
    if (busy.current || !eligible) return;
    busy.current = true;
    setPending(true);
    setError("");
    try {
      const job = await createPromptOptimization({
        sourceRunId,
        ...(metricIds.length ? { metricIds } : {}),
        iterations,
        maxCandidates,
        randomSeed,
      });
      setSelected(job.id);
      setOffset(0);
      await query.refetch();
    } catch (problem) {
      setError(explainError(problem));
    } finally {
      busy.current = false;
      setPending(false);
    }
  };
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">GEPA WORKSPACE</span>
          <h1>Prompt optimizations</h1>
          <p>
            Optimize a completed LOCAL prompt run, inspect candidates and evaluate them against the
            baseline.
          </p>
        </div>
      </div>
      <form
        className="panel editor-form"
        onSubmit={(event) => {
          event.preventDefault();
          void start();
        }}
      >
        <h2>Start optimization</h2>
        <fieldset disabled={pending}>
          <label>
            Completed source run ID
            <input
              required
              value={sourceRunId}
              onChange={(event) => {
                setSourceRunId(event.target.value.trim());
                setMetricIds([]);
              }}
              placeholder="UUID"
            />
          </label>
          {validId && (
            <DataState
              pending={source.isPending}
              error={source.error}
              retry={() => void source.refetch()}
            />
          )}
          {source.data && !eligible && (
            <p role="alert">The source run must be COMPLETED with a LOCAL prompt snapshot.</p>
          )}
          {eligible && (
            <fieldset>
              <legend>Metrics (none selected uses all source metrics)</legend>
              {source.data?.snapshot.scorecard.metrics.map((metric) => (
                <label key={metric.id}>
                  <input
                    type="checkbox"
                    checked={metricIds.includes(metric.id)}
                    onChange={(event) =>
                      setMetricIds(
                        event.target.checked
                          ? [...metricIds, metric.id]
                          : metricIds.filter((id) => id !== metric.id),
                      )
                    }
                  />
                  {metric.id}
                </label>
              ))}
            </fieldset>
          )}
          <label>
            Iterations
            <input
              type="number"
              required
              min={1}
              max={10}
              value={iterations}
              onChange={(event) => setIterations(event.target.valueAsNumber)}
            />
          </label>
          <label>
            Maximum candidates
            <input
              type="number"
              required
              min={1}
              max={5}
              value={maxCandidates}
              onChange={(event) => setMaxCandidates(event.target.valueAsNumber)}
            />
          </label>
          <label>
            Random seed
            <input
              type="number"
              required
              min={0}
              max={2147483647}
              value={randomSeed}
              onChange={(event) => setRandomSeed(event.target.valueAsNumber)}
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <p>Starting an optimizer executes the configured model and may incur costs.</p>
          <button type="submit" className="button primary" disabled={!eligible || pending}>
            {pending ? "Starting…" : "Start optimizer"}
          </button>
        </fieldset>
      </form>
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {query.data && (
        <section className="panel">
          <h2>Jobs</h2>
          {!query.data.data.length && <p>No optimization jobs yet.</p>}
          <div className="table-scroll">
            <table>
              <caption className="sr-only">Optimization jobs</caption>
              <thead>
                <tr>
                  <th>Job</th>
                  <th>Status</th>
                  <th>Source run</th>
                  <th>Candidates</th>
                </tr>
              </thead>
              <tbody>
                {query.data.data.map((job) => (
                  <tr key={job.id}>
                    <td>
                      <button className="button" type="button" onClick={() => setSelected(job.id)}>
                        Inspect {job.id.slice(0, 8)}
                      </button>
                    </td>
                    <td>
                      {job.status}
                      {job.error && <p>{job.error}</p>}
                    </td>
                    <td>
                      <Link to="/runs/$runId" params={{ runId: job.sourceRunId }}>
                        {job.sourceRunId.slice(0, 8)}
                      </Link>
                    </td>
                    <td>{job.candidates.length}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pager
            offset={offset}
            total={query.data.pagination.total}
            busy={query.isFetching}
            onChange={setOffset}
          />
        </section>
      )}
      {selected && <OptimizationDetail key={selected} id={selected} />}
    </>
  );
}
