import { createFileRoute, Link } from "@tanstack/react-router";
import { useState } from "react";
import { useListExperiments } from "../api/generated/client";
import { DataState } from "../components/data-state";
import { Pager } from "../components/pager";

export const Route = createFileRoute("/experiments")({ component: Experiments });
function Experiments() {
  const [offset, setOffset] = useState(0);
  const query = useListExperiments(
    { offset, limit: 10, order: "DESC", sortBy: "CREATED_AT" },
    { query: { refetchInterval: 5000 } },
  );
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">COMPARE WITH EVIDENCE</span>
          <h1>Experiments</h1>
          <p>One dataset. Multiple variants. Measured trade-offs.</p>
        </div>
        <Link to="/experiments/new" className="button primary">
          Create experiment
        </Link>
      </div>
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {query.data && (
        <section className="panel">
          {!query.data.data.length ? (
            <p className="empty-state">No experiments yet.</p>
          ) : (
            <div className="table-scroll">
              <table>
                <caption className="sr-only">Experiments</caption>
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Status</th>
                    <th>Variants</th>
                    <th>Arena</th>
                    <th>Created</th>
                  </tr>
                </thead>
                <tbody>
                  {query.data.data.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <Link to="/experiments/$experimentId" params={{ experimentId: item.id }}>
                          {item.name}
                        </Link>
                      </td>
                      <td>
                        <span className={`badge status-${item.status.toLowerCase()}`}>
                          {item.status}
                        </span>
                      </td>
                      <td>{item.variants.length}</td>
                      <td>{item.arenaStatus}</td>
                      <td>{new Date(item.createdAt).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pager
            offset={offset}
            total={query.data.pagination.total}
            busy={query.isFetching}
            onChange={setOffset}
          />
        </section>
      )}
    </>
  );
}
