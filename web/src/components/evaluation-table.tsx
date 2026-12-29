import type { Evaluation } from "../api/generated/models";

export function EvaluationTable({ evaluations }: { evaluations: Evaluation[] }) {
  if (!evaluations.length)
    return (
      <div className="data-state">
        <strong>No evaluations yet</strong>
        <p>
          Create your first evaluation through the API or run the demo to populate this workspace.
        </p>
      </div>
    );
  return (
    <div className="table-scroll">
      <table>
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
                <span className="table-title">{evaluation.name}</span>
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
