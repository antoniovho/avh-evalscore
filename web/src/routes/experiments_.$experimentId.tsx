import { createFileRoute, Link } from "@tanstack/react-router";
import { useGetExperiment, useGetExperimentLeaderboard } from "../api/generated/client";
import { DataState } from "../components/data-state";
import { CaseHeatmap } from "../features/experiments/case-heatmap";
import { Leaderboard } from "../features/experiments/leaderboard";
export const Route = createFileRoute("/experiments_/$experimentId")({
  component: ExperimentDetail,
});
function ExperimentDetail() {
  const { experimentId } = Route.useParams();
  return <ExperimentWorkspace key={experimentId} experimentId={experimentId} />;
}
function ExperimentWorkspace({ experimentId }: { experimentId: string }) {
  const query = useGetExperiment(experimentId, {
    query: {
      refetchInterval: (state) => (state.state.data?.status === "RUNNING" ? 2000 : false),
    },
  });
  const terminal = !!query.data && query.data.status !== "RUNNING";
  const leaderboard = useGetExperimentLeaderboard(experimentId, {
    query: { enabled: terminal, retry: false },
  });
  if (!query.data)
    return (
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
    );
  const experiment = query.data;
  return (
    <>
      <Link to="/experiments" className="text-link">
        ← All experiments
      </Link>
      <div className="page-heading">
        <div>
          <span className="eyebrow">EXPERIMENT</span>
          <h1>{experiment.name}</h1>
          <p>{experiment.description}</p>
          <span className={`badge status-${experiment.status.toLowerCase()}`}>
            {experiment.status}
          </span>
        </div>
        <Link
          to="/evaluations/$evaluationId"
          params={{ evaluationId: experiment.evaluationId }}
          className="button"
        >
          View suite
        </Link>
      </div>
      <section className="panel editor-form">
        <h2>Execution progress</h2>
        <p>
          Baseline: {experiment.baselineVariant} · {experiment.repetitions} repetitions · Arena:{" "}
          {experiment.arenaStatus}
        </p>
        {experiment.arenaError && (
          <p role="alert" className="form-error">
            {experiment.arenaError}
          </p>
        )}
        <div className="variant-links">
          {experiment.variants.map((variant) => (
            <Link
              key={variant.runId}
              to="/runs/$runId"
              params={{ runId: variant.runId }}
              className="button"
            >
              {variant.name} · {variant.runStatus}
            </Link>
          ))}
        </div>
        {!terminal && (
          <p role="status">Runs or arena are still processing. Progress refreshes automatically.</p>
        )}
      </section>
      {terminal && (
        <>
          <DataState
            pending={leaderboard.isPending}
            error={leaderboard.error}
            retry={() => void leaderboard.refetch()}
          />
          {leaderboard.data && <Leaderboard data={leaderboard.data} />}
          <CaseHeatmap experimentId={experimentId} variants={experiment.variants} />
        </>
      )}
    </>
  );
}
