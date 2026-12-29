import { createFileRoute, Link } from "@tanstack/react-router";
import { ExperimentForm } from "../features/experiments/experiment-form";
export const Route = createFileRoute("/experiments_/new")({ component: NewExperiment });
function NewExperiment() {
  return (
    <>
      <Link to="/experiments" className="text-link">
        ← All experiments
      </Link>
      <div className="page-heading">
        <div>
          <span className="eyebrow">EXPERIMENT DESIGN</span>
          <h1>Create experiment</h1>
          <p>Keep cases and scorecard fixed while varying the target, model or prompt.</p>
        </div>
      </div>
      <ExperimentForm />
    </>
  );
}
