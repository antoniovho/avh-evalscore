import { useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useRef, useState } from "react";
import {
  createOptimizationExperiment,
  useGetPromptOptimization,
  useGetPromptVersion,
} from "../../api/generated/client";
import type { PromptRef } from "../../api/generated/models";
import { DataState } from "../../components/data-state";
import { explainError } from "../evaluations/validation";
import { VersionDiff } from "./prompt-editor";

export function OptimizationDetail({ id }: { id: string }) {
  const query = useGetPromptOptimization(id, {
    query: {
      refetchInterval: (query) =>
        ["PENDING", "RUNNING"].includes(query.state.data?.status ?? "") ? 2000 : false,
    },
  });
  const [candidate, setCandidate] = useState(0);
  const [name, setName] = useState("");
  const [repetitions, setRepetitions] = useState(1);
  const [pending, setPending] = useState(false);
  const busy = useRef(false);
  const [error, setError] = useState("");
  const [experimentId, setExperimentId] = useState("");
  const cache = useQueryClient();
  const job = query.data;
  const create = async () => {
    if (busy.current || experimentId) return;
    busy.current = true;
    setPending(true);
    setError("");
    try {
      const experiment = await createOptimizationExperiment(id, { name, repetitions });
      setExperimentId(experiment.id);
      await cache.invalidateQueries();
    } catch (problem) {
      setError(explainError(problem));
    } finally {
      busy.current = false;
      setPending(false);
    }
  };
  return (
    <section className="panel editor-form">
      <h2>Optimization details</h2>
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {job && (
        <>
          <p>
            {job.id} · {job.status} · {job.algorithm}
          </p>
          <p>
            Metrics: {job.metricIds.join(", ")} · Training cases: {job.trainingCaseIds.length} ·
            Iterations: {job.iterations} · Seed: {job.randomSeed}
          </p>
          {job.error && <p role="alert">{job.error}</p>}
          {job.candidates.length > 0 && (
            <>
              <label>
                Candidate to inspect
                <select
                  value={candidate}
                  onChange={(event) => setCandidate(Number(event.target.value))}
                >
                  {job.candidates.map((item, index) => (
                    <option
                      key={`${item.promptRef.promptId}-${item.promptRef.version}`}
                      value={index}
                    >
                      Candidate {index + 1} · v{item.promptRef.version} ·{" "}
                      {item.changedFromBase ? "changed" : "unchanged"}
                    </option>
                  ))}
                </select>
              </label>
              {job.candidates[candidate] && (
                <CandidateDiff
                  base={job.basePromptRef}
                  candidate={job.candidates[candidate].promptRef}
                />
              )}
            </>
          )}
          {job.status === "COMPLETED" && !job.candidates.length && (
            <p>No candidates were produced.</p>
          )}
          {job.status === "COMPLETED" && job.candidates.length > 0 && (
            <form
              onSubmit={(event) => {
                event.preventDefault();
                void create();
              }}
            >
              <fieldset disabled={pending || !!experimentId}>
                <legend>Evaluate candidates</legend>
                <p>
                  This experiment includes the original baseline and all {job.candidates.length}{" "}
                  candidates, using the full source dataset. The inspection selection does not
                  filter candidates.
                </p>
                <label>
                  Experiment name
                  <input
                    required
                    maxLength={255}
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                  />
                </label>
                <label>
                  Repetitions
                  <input
                    type="number"
                    required
                    min={1}
                    max={10}
                    value={repetitions}
                    onChange={(event) => setRepetitions(event.target.valueAsNumber)}
                  />
                </label>
                <button type="submit" className="button primary">
                  {pending ? "Creating…" : "Create experiment"}
                </button>
              </fieldset>
            </form>
          )}
          {error && <p role="alert">{error}</p>}
          {experimentId && (
            <Link className="button" to="/experiments/$experimentId" params={{ experimentId }}>
              Open experiment
            </Link>
          )}
        </>
      )}
    </section>
  );
}
function CandidateDiff({ base, candidate }: { base: PromptRef; candidate: PromptRef }) {
  const original = useGetPromptVersion(base.promptId, base.version ?? 1);
  const proposed = useGetPromptVersion(candidate.promptId, candidate.version ?? 1);
  return (
    <>
      <DataState
        pending={original.isPending || proposed.isPending}
        error={original.error ?? proposed.error}
        retry={() => {
          void original.refetch();
          void proposed.refetch();
        }}
      />
      {original.data && proposed.data && <VersionDiff left={original.data} right={proposed.data} />}
    </>
  );
}
