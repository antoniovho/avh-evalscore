import { Link } from "@tanstack/react-router";
import type { Evaluation } from "../api/generated/models";

export function EvaluationTable({ evaluations }: { evaluations: Evaluation[] }) {
  if (!evaluations.length)
    return (
      <div className="data-state">
        <strong>No evaluations yet</strong>
        <p>Create your first evaluation to define its target and scorecard.</p>
      </div>
    );
  return (
    <div className="table-scroll">
      <table className="evaluation-table">
        <caption className="sr-only">Evaluation suites</caption>
        <thead>
          <tr>
            <th>Name</th>
            <th>Target</th>
            <th>Metrics</th>
            <th>Updated</th>
          </tr>
        </thead>
        <tbody>
          {evaluations.map((evaluation) => (
            <tr key={evaluation.id}>
              <td>
                <Link
                  className="table-title text-link"
                  to="/evaluations/$evaluationId"
                  params={{ evaluationId: evaluation.id }}
                >
                  {evaluation.name}
                </Link>
                <small>{evaluation.description || evaluation.id}</small>
              </td>
              <td>
                <span className="badge">{evaluation.target.kind}</span>
              </td>
              <td>{evaluation.scorecard.metrics.length}</td>
              <td>
                <time dateTime={evaluation.updatedAt}>
                  {new Intl.DateTimeFormat("en", { dateStyle: "medium" }).format(
                    new Date(evaluation.updatedAt),
                  )}
                </time>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
