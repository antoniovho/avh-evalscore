import { createFileRoute, Link } from "@tanstack/react-router";
import { useState } from "react";
import { useListImportedTraces } from "../api/generated/client";
import type { ImportedTrace } from "../api/generated/models";
import { DataState } from "../components/data-state";
import { Pager } from "../components/pager";
import { TraceImportForm } from "../features/traces/import-form";
import { TraceRunForm } from "../features/traces/trace-run-form";
export const Route = createFileRoute("/traces")({ component: Traces });
function Traces() {
  const [offset, setOffset] = useState(0);
  const [traceId, setTraceId] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [filters, setFilters] = useState<{ traceId?: string; sessionId?: string }>({});
  const [selected, setSelected] = useState<ImportedTrace[]>([]);
  const query = useListImportedTraces({ offset, limit: 10, ...filters });
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>Imported traces</h1>
          <p>Stored external evidence for offline evaluation.</p>
        </div>
      </div>
      <details className="panel">
        <summary>Import trace JSON</summary>
        <TraceImportForm />
      </details>
      <form
        className="panel editor-form"
        onSubmit={(event) => {
          event.preventDefault();
          setFilters({ traceId: traceId || undefined, sessionId: sessionId || undefined });
          setOffset(0);
        }}
      >
        <label>
          External trace ID
          <input
            maxLength={255}
            value={traceId}
            onChange={(event) => setTraceId(event.target.value)}
          />
        </label>
        <label>
          Session ID
          <input
            maxLength={255}
            value={sessionId}
            onChange={(event) => setSessionId(event.target.value)}
          />
        </label>
        <button className="button" type="submit">
          Apply filters
        </button>
      </form>
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {query.data && (
        <section className="panel">
          <div className="table-scroll">
            <table className="trace-table">
              <caption className="sr-only">Imported trace snapshots</caption>
              <thead>
                <tr>
                  <th>Select</th>
                  <th>External trace</th>
                  <th>Session</th>
                  <th>Output preview</th>
                  <th>Imported</th>
                </tr>
              </thead>
              <tbody>
                {query.data.data.map((trace) => {
                  const checked = selected.some((item) => item.id === trace.id);
                  return (
                    <tr key={trace.id}>
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`Select ${trace.traceId}`}
                          checked={checked}
                          disabled={!checked && selected.length >= 100}
                          onChange={(event) =>
                            setSelected(
                              event.target.checked
                                ? [...selected, trace]
                                : selected.filter((item) => item.id !== trace.id),
                            )
                          }
                        />
                      </td>
                      <td>
                        <Link to="/traces/$traceId" params={{ traceId: trace.id }}>
                          {trace.traceId}
                        </Link>
                        <small className="muted"> · Snapshot {trace.id.slice(0, 8)}</small>
                      </td>
                      <td>{trace.sessionId ?? "—"}</td>
                      <td>
                        <span className="case-preview">
                          {trace.output.slice(0, 160) || "No final text"}
                        </span>
                      </td>
                      <td>{new Date(trace.createdAt).toLocaleString()}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {!query.data.data.length && <p>No imported traces match these filters.</p>}
          <Pager
            offset={offset}
            total={query.data.pagination.total}
            busy={query.isFetching}
            onChange={setOffset}
          />
        </section>
      )}
      {selected.length > 0 && (
        <>
          <section className="panel editor-form">
            <h2>{selected.length} selected snapshots</h2>
            <p>Selection is retained across pages and filters (maximum 100).</p>
            {selected.map((trace) => (
              <button
                type="button"
                className="button"
                key={trace.id}
                onClick={() => setSelected(selected.filter((item) => item.id !== trace.id))}
              >
                Remove {trace.traceId}
              </button>
            ))}
            <button type="button" className="button" onClick={() => setSelected([])}>
              Clear selection
            </button>
          </section>
          <TraceRunForm traces={selected} />
        </>
      )}
    </>
  );
}
