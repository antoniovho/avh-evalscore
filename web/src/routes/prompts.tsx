import { createFileRoute, Link } from "@tanstack/react-router";
import { useState } from "react";
import { useListPrompts } from "../api/generated/client";
import { DataState } from "../components/data-state";
import { Pager } from "../components/pager";
import { RemotePrompts } from "../features/prompts/remote-prompts";
export const Route = createFileRoute("/prompts")({ component: Prompts });
function Prompts() {
  const [offset, setOffset] = useState(0);
  const query = useListPrompts({ offset, limit: 10 });
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">VERSIONED REGISTRY</span>
          <h1>Prompts</h1>
          <p>Immutable prompt versions with explicit provenance.</p>
        </div>
        <Link to="/prompts/new" className="button primary">
          Create prompt
        </Link>
      </div>
      <RemotePrompts />
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {query.data && (
        <section className="panel">
          <div className="table-scroll">
            {!query.data.data.length && <p>No local prompts yet.</p>}
            <table>
              <caption className="sr-only">Prompt registry</caption>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Latest version</th>
                  <th>Updated</th>
                </tr>
              </thead>
              <tbody>
                {query.data.data.map((prompt) => (
                  <tr key={prompt.id}>
                    <td>
                      <Link to="/prompts/$promptId" params={{ promptId: prompt.id }}>
                        {prompt.name}
                      </Link>
                    </td>
                    <td>v{prompt.latestVersion}</td>
                    <td>{new Date(prompt.updatedAt).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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
