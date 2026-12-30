import { createFileRoute, Link } from "@tanstack/react-router";
import { useGetImportedTrace } from "../api/generated/client";
import { DataState } from "../components/data-state";
import { TraceView } from "../features/runs/trace-view";
import { TraceRunForm } from "../features/traces/trace-run-form";
export const Route = createFileRoute("/traces_/$traceId")({ component: TraceDetail });
function TraceDetail() {
  const { traceId } = Route.useParams();
  const query = useGetImportedTrace(traceId);
  return (
    <>
      <Link className="text-link" to="/traces">
        ← Imported traces
      </Link>
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {query.data && (
        <>
          <div className="page-heading">
            <div>
              <h1>Trace {query.data.traceId}</h1>
              <p>
                Snapshot {query.data.id} · Session {query.data.sessionId ?? "none"}
              </p>
            </div>
          </div>
          <section className="panel editor-form">
            <h2>Final textual output</h2>
            <pre>
              {query.data.output || "No final text: evaluation will produce an ERROR result."}
            </pre>
            <h2>Stored execution evidence</h2>
            <TraceView trace={query.data.trace} />
            <details>
              <summary>Complete snapshot JSON</summary>
              <pre>{JSON.stringify(query.data, null, 2)}</pre>
            </details>
          </section>
          <TraceRunForm key={traceId} traces={[query.data]} />
        </>
      )}
    </>
  );
}
