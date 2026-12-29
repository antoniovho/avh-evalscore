import { createFileRoute, Link } from "@tanstack/react-router";
import { useState } from "react";
import { useListEvaluations } from "../api/generated/client";
import { DataState } from "../components/data-state";
import { EvaluationTable } from "../components/evaluation-table";

export const Route = createFileRoute("/evaluations")({ component: Evaluations });

function Evaluations() {
  const [offset, setOffset] = useState(0);
  const [name, setName] = useState("");
  const query = useListEvaluations({
    offset,
    limit: 10,
    ...(name.trim() ? { name: name.trim() } : {}),
  });
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">EVALUATION LIBRARY</span>
          <h1>Evaluations</h1>
          <p>Browse your reusable suites, targets and scorecards.</p>
        </div>
        <Link to="/evaluations/new" className="button primary">
          Create evaluation
        </Link>
      </div>
      <section className="panel">
        <div className="panel-heading">
          <label>
            Search evaluations
            <input
              type="search"
              maxLength={255}
              value={name}
              onChange={(event) => {
                setName(event.target.value);
                setOffset(0);
              }}
            />
          </label>
        </div>
        <DataState
          pending={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
        />
        {query.data && <EvaluationTable evaluations={query.data.data} />}
        <div className="pagination">
          <span>
            {query.data
              ? `${query.data.pagination.total} evaluations · Page ${Math.floor(offset / 10) + 1}`
              : "Evaluation list"}
          </span>
          <div>
            <button
              type="button"
              className="button"
              disabled={offset === 0 || query.isFetching}
              onClick={() => setOffset(Math.max(0, offset - 10))}
            >
              Previous
            </button>
            <button
              type="button"
              className="button"
              disabled={
                !query.data || offset + 10 >= query.data.pagination.total || query.isFetching
              }
              onClick={() => setOffset(offset + 10)}
            >
              Next
            </button>
          </div>
        </div>
      </section>
    </>
  );
}
