import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useRef, useState } from "react";
import {
  scheduleTraceRun,
  useGetEvaluation,
  useListEvaluationCases,
  useListEvaluations,
} from "../../api/generated/client";
import type { Evaluation, ImportedTrace } from "../../api/generated/models";
import { DataState } from "../../components/data-state";
import { Pager } from "../../components/pager";
import { explainError } from "../evaluations/validation";
import { traceRunRequest } from "./validation";

export function TraceRunForm({ traces }: { traces: ImportedTrace[] }) {
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [evaluationId, setEvaluationId] = useState("");
  const suites = useListEvaluations({ name: search || undefined, offset, limit: 10 });
  const suite = useGetEvaluation(evaluationId, { query: { enabled: !!evaluationId } });
  return (
    <section className="panel editor-form">
      <h2>Evaluate with scorecard</h2>
      <p>
        Bind each selected snapshot to an existing case. The run pins the selected evidence and
        scorecard with one attempt per case. The target is not invoked; judge-based metrics can
        still invoke a model and incur costs.
      </p>
      <label>
        Find evaluation
        <input
          value={search}
          onChange={(event) => {
            setSearch(event.target.value);
            setOffset(0);
          }}
        />
      </label>
      <DataState
        pending={suites.isPending}
        error={suites.error}
        retry={() => void suites.refetch()}
      />
      <label>
        Evaluation
        <select value={evaluationId} onChange={(event) => setEvaluationId(event.target.value)}>
          <option value="">Select evaluation</option>
          {evaluationId && !suites.data?.data.some((item) => item.id === evaluationId) && (
            <option value={evaluationId}>{suite.data?.name ?? evaluationId}</option>
          )}
          {suites.data?.data.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </select>
      </label>
      <Pager
        offset={offset}
        total={suites.data?.pagination.total ?? 0}
        busy={suites.isFetching}
        onChange={setOffset}
      />
      {evaluationId && (
        <DataState
          pending={suite.isPending}
          error={suite.error}
          retry={() => void suite.refetch()}
        />
      )}
      {suite.data && (
        <Bindings
          key={`${suite.data.id}-${traces.map((trace) => trace.id).join(",")}`}
          evaluation={suite.data}
          traces={traces}
        />
      )}
    </section>
  );
}
function Bindings({ evaluation, traces }: { evaluation: Evaluation; traces: ImportedTrace[] }) {
  const [offset, setOffset] = useState(0);
  const cases = useListEvaluationCases(evaluation.id, { offset, limit: 10 });
  const [bindings, setBindings] = useState<Record<string, string>>({});
  const [review, setReview] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const busy = useRef(false);
  const cache = useQueryClient();
  const navigate = useNavigate();
  const request = () =>
    traceRunRequest(
      traces.map((trace) => ({ traceId: trace.id, caseId: bindings[trace.id] ?? "" })),
    );
  const submit = async () => {
    if (busy.current) return;
    busy.current = true;
    setPending(true);
    setError("");
    try {
      const run = await scheduleTraceRun(evaluation.id, request());
      await cache.invalidateQueries({ queryKey: [`/v1/evaluations/${evaluation.id}/runs`] });
      await navigate({ to: "/runs/$runId", params: { runId: run.id } });
    } catch (problem) {
      setError(explainError(problem));
    } finally {
      busy.current = false;
      setPending(false);
    }
  };
  return (
    <div className="editor-form">
      <h3>Case bindings</h3>
      <DataState pending={cases.isPending} error={cases.error} retry={() => void cases.refetch()} />
      {cases.data?.pagination.total === 0 && (
        <p>Add cases to this evaluation before scheduling a trace run.</p>
      )}
      {traces.map((trace) => (
        <label key={trace.id}>
          Case for {trace.traceId}
          <select
            disabled={pending}
            value={bindings[trace.id] ?? ""}
            onChange={(event) => {
              setBindings({ ...bindings, [trace.id]: event.target.value });
              setReview(false);
            }}
          >
            <option value="">Select case</option>
            {bindings[trace.id] &&
              !cases.data?.data.some((item) => item.id === bindings[trace.id]) && (
                <option value={bindings[trace.id]}>{bindings[trace.id]} (selected)</option>
              )}
            {cases.data?.data.map((item) => (
              <option key={item.id} value={item.id}>
                {item.id.slice(0, 8)} · {item.kind} ·{" "}
                {item.expectedOutput?.slice(0, 80) ?? "No expected output"}
              </option>
            ))}
          </select>
        </label>
      ))}
      <Pager
        offset={offset}
        total={cases.data?.pagination.total ?? 0}
        busy={cases.isFetching || pending}
        onChange={setOffset}
      />
      {error && <p role="alert">{error}</p>}
      <button
        type="button"
        className="button"
        disabled={pending || !traces.length}
        onClick={() => {
          try {
            request();
            setError("");
            setReview(true);
          } catch (problem) {
            setError(explainError(problem));
          }
        }}
      >
        Review trace run
      </button>
      {review && (
        <section aria-label="Trace run review">
          <h3>Review imported evaluation</h3>
          {traces.map((trace) => (
            <p className="prompt-provenance" key={trace.id}>
              {trace.traceId} · Snapshot {trace.id} → Case {bindings[trace.id]}
            </p>
          ))}
          <p>{traces.length} case bindings · 1 attempt per case · execution mode IMPORTED</p>
          <p>
            Scorecard:{" "}
            {evaluation.scorecard.metrics
              .map((metric) => `${metric.id} (${metric.kind}, threshold ${metric.threshold})`)
              .join(", ")}
          </p>
          <p>
            Missing final text or recorded execution errors produce ERROR results, not quality
            failures.
          </p>
          <button
            type="button"
            className="button primary"
            disabled={pending}
            onClick={() => void submit()}
          >
            {pending ? "Scheduling…" : "Evaluate selected traces"}
          </button>
        </section>
      )}
    </div>
  );
}
