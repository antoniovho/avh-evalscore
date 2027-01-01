import { createFileRoute, Link } from "@tanstack/react-router";
import { useState } from "react";
import { useListEvaluations } from "../api/generated/client";
import { DataState } from "../components/data-state";
import { EvaluationTable } from "../components/evaluation-table";
import { Pager } from "../components/pager";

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
        {query.data && (
          <Pager
            offset={offset}
            total={query.data.pagination.total}
            busy={query.isFetching}
            onChange={setOffset}
            itemLabel="evaluations"
          />
        )}
      </section>
    </>
  );
}
