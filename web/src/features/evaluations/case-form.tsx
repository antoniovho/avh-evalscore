import { useState } from "react";
import type {
  CreateEvaluationCaseRequest,
  EvaluationCase,
  EvaluationCaseKind,
} from "../../api/generated/models";
import { JsonField } from "../../components/json-field";
import { explainError, parseCase } from "./validation";

export function CaseForm({
  initial,
  onSave,
  onCancel,
}: {
  initial?: EvaluationCase;
  onSave: (request: CreateEvaluationCaseRequest) => Promise<void>;
  onCancel: () => void;
}) {
  const [kind, setKind] = useState<EvaluationCaseKind>(initial?.kind ?? "SINGLE_TURN");
  const [input, setInput] = useState(initial && "input" in initial ? initial.input : "");
  const [expected, setExpected] = useState(initial?.expectedOutput ?? "");
  const [messages, setMessages] = useState(
    JSON.stringify(
      initial?.kind === "MULTI_TURN" ? initial.messages : [{ role: "user", content: "" }],
      null,
      2,
    ),
  );
  const [trajectory, setTrajectory] = useState(
    JSON.stringify(
      initial?.kind === "TRAJECTORY"
        ? initial.trajectory
        : { expectedSteps: [{ kind: "MODEL", name: "" }], strictOrder: true },
      null,
      2,
    ),
  );
  const [extras, setExtras] = useState(
    JSON.stringify(
      initial
        ? Object.fromEntries(
            Object.entries(initial).filter(([key]) =>
              ["context", "retrievalContext", "variables", "expectedTools", "tags"].includes(key),
            ),
          )
        : {},
      null,
      2,
    ),
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  return (
    <form
      className="editor-form"
      onSubmit={async (event) => {
        event.preventDefault();
        setBusy(true);
        setError("");
        try {
          const additional: unknown = JSON.parse(extras);
          if (!additional || typeof additional !== "object" || Array.isArray(additional))
            throw new Error("Additional case fields must be a JSON object.");
          const request = parseCase({
            ...additional,
            kind,
            expectedOutput: expected || null,
            ...(kind === "MULTI_TURN" ? { messages: JSON.parse(messages) } : { input }),
            ...(kind === "TRAJECTORY" ? { trajectory: JSON.parse(trajectory) } : {}),
          });
          await onSave(request);
        } catch (problem) {
          setError(explainError(problem));
        } finally {
          setBusy(false);
        }
      }}
    >
      <h2>{initial ? "Edit case" : "Add case"}</h2>
      <fieldset disabled={busy}>
        <label>
          Case kind
          <select
            aria-label="Case kind"
            value={kind}
            onChange={(event) => setKind(event.target.value as EvaluationCaseKind)}
          >
            <option>SINGLE_TURN</option>
            <option>MULTI_TURN</option>
            <option>TRAJECTORY</option>
          </select>
        </label>
        {kind === "MULTI_TURN" ? (
          <JsonField label="Conversation messages" value={messages} onChange={setMessages} />
        ) : (
          <label>
            Input
            <textarea
              aria-label="Input"
              required
              maxLength={50000}
              value={input}
              onChange={(event) => setInput(event.target.value)}
            />
          </label>
        )}
        <label>
          Expected output
          <textarea
            aria-label="Expected output"
            maxLength={50000}
            value={expected}
            onChange={(event) => setExpected(event.target.value)}
          />
        </label>
        {kind === "TRAJECTORY" && (
          <JsonField label="Trajectory expectations" value={trajectory} onChange={setTrajectory} />
        )}
        <details>
          <summary>Context, retrieval context, variables, expected tools and tags</summary>
          <JsonField label="Additional case fields" value={extras} onChange={setExtras} />
        </details>
      </fieldset>
      {error && (
        <p role="alert" className="form-error">
          {error}
        </p>
      )}
      <div className="actions">
        <button className="button primary" type="submit" disabled={busy}>
          {busy ? "Saving…" : "Save case"}
        </button>
        <button type="button" className="button" disabled={busy} onClick={onCancel}>
          Cancel editing
        </button>
      </div>
    </form>
  );
}
