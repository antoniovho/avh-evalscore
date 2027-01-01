import { useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useRef, useState } from "react";
import { importTraces } from "../../api/generated/client";
import type { ImportedTrace } from "../../api/generated/models";
import { JsonField } from "../../components/json-field";
import { explainError } from "../evaluations/validation";
import { parseTraceImport } from "./validation";

export function TraceImportForm() {
  const [text, setText] = useState("");
  const [pending, setPending] = useState(false);
  const busy = useRef(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState<ImportedTrace[]>([]);
  const cache = useQueryClient();
  const submit = async () => {
    if (busy.current) return;
    busy.current = true;
    setPending(true);
    setError("");
    setSaved([]);
    try {
      const request = parseTraceImport(text);
      const response = await importTraces(request);
      setSaved(response.data);
      await cache.invalidateQueries({ queryKey: ["/v1/traces"] });
    } catch (problem) {
      setError(explainError(problem));
    } finally {
      busy.current = false;
      setPending(false);
    }
  };
  return (
    <section className="panel editor-form">
      <h2>Import evidence</h2>
      <p>
        Paste a normalized trace object or a StandardLoggingPayload event array (up to 100 events, 5
        MiB). Identical retries reuse the stored snapshot. Imports do not invoke models.
      </p>
      <JsonField label="Trace JSON" value={text} onChange={setText} />
      <button
        type="button"
        className="button primary"
        disabled={pending || !text.trim()}
        onClick={() => void submit()}
      >
        {pending ? "Importing…" : "Import traces"}
      </button>
      {error && <p role="alert">{error}</p>}
      {saved.length > 0 && (
        <div role="status">
          <p>{saved.length} trace snapshots available.</p>
          {saved.map((trace) => (
            <p key={trace.id}>
              <Link to="/traces/$traceId" params={{ traceId: trace.id }}>
                {trace.traceId}
              </Link>
            </p>
          ))}
        </div>
      )}
    </section>
  );
}
