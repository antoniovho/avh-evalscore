import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowRight, BookOpen, FlaskConical, Layers, SlidersHorizontal } from "lucide-react";
import {
  useListCatalogMetrics,
  useListEvaluations,
  useListJudgeProfiles,
  useListTargetProfiles,
} from "../api/generated/client";
import { DataState } from "../components/data-state";
import { EvaluationTable } from "../components/evaluation-table";

export const Route = createFileRoute("/")({ component: Overview });

function Overview() {
  const evaluations = useListEvaluations({ limit: 5, offset: 0 });
  const metrics = useListCatalogMetrics();
  const judges = useListJudgeProfiles();
  const targets = useListTargetProfiles();
  const stats = [
    {
      label: "Evaluation suites",
      value: evaluations.data?.pagination.total,
      icon: FlaskConical,
      error: evaluations.isError,
      detail: "Reusable test collections",
    },
    {
      label: "Available metrics",
      value: metrics.data?.data.length,
      icon: SlidersHorizontal,
      error: metrics.isError,
      detail: "Ways to measure quality",
    },
    {
      label: "Judge profiles",
      value: judges.data?.data.length,
      icon: BookOpen,
      error: judges.isError,
      detail: "Configured evaluators",
    },
    {
      label: "Target profiles",
      value: targets.data?.data.length,
      icon: Layers,
      error: targets.isError,
      detail: "Connected model providers",
    },
  ];
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">YOUR WORKSPACE, AT A GLANCE</span>
          <h1>Evaluation overview</h1>
          <p>A clear view of your evaluations and the tools behind them.</p>
        </div>
        <Link to="/evaluations" className="button primary">
          Explore evaluations <ArrowRight size={16} />
        </Link>
      </div>
      <section className="stats-grid" aria-label="Workspace statistics">
        {stats.map(({ label, value, icon: Icon, detail, error }) => (
          <article className="stat-card" key={label}>
            <div>
              <span>{label}</span>
              <Icon size={18} />
            </div>
            <strong>{value ?? (error ? "Unavailable" : "…")}</strong>
            <small>{detail}</small>
          </article>
        ))}
      </section>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">EVALUATION LIBRARY</span>
            <h2>Your evaluation suites</h2>
          </div>
          <Link to="/evaluations" className="text-link">
            View all <ArrowRight size={16} />
          </Link>
        </div>
        <DataState
          pending={evaluations.isPending}
          error={evaluations.error}
          retry={() => void evaluations.refetch()}
        />
        {evaluations.data && <EvaluationTable evaluations={evaluations.data.data} />}
      </section>
      <section className="discovery">
        <div className="discovery-icon">
          <SlidersHorizontal size={26} />
        </div>
        <div>
          <span className="eyebrow">DEFINE WHAT GOOD LOOKS LIKE</span>
          <h2>The right metric for every question.</h2>
          <p>
            Explore quality, safety and conversational metrics. See what each one measures and the
            inputs it needs.
          </p>
          <Link to="/metrics" className="text-link">
            Browse the metric catalog <ArrowRight size={16} />
          </Link>
        </div>
        <div className="metric-decoration" aria-hidden="true">
          <span>QUALITY</span>
          <span>SAFETY</span>
          <span>RELIABILITY</span>
        </div>
      </section>
    </>
  );
}
