import { useState } from "react";
import { createPrompt, createPromptVersion } from "../../api/generated/client";
import type { Prompt, PromptMessage, PromptVersion } from "../../api/generated/models";
import { JsonField } from "../../components/json-field";
import { explainError } from "../evaluations/validation";
import { variables } from "./prompt-utils";
export function PromptEditor({
  initial,
  onSaved,
}: {
  initial?: Prompt;
  onSaved: (prompt: Prompt) => void;
}) {
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [messages, setMessages] = useState<PromptMessage[]>([{ role: "system", content: "" }]);
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const save = async () => {
    try {
      const result = initial
        ? await createPromptVersion(initial.id, { messages, notes, origin: "MANUAL" })
        : await createPrompt({ name, description, messages, notes, origin: "MANUAL" });
      onSaved(initial ? { ...initial, latestVersion: result.version } : result);
    } catch (problem) {
      setError(explainError(problem));
    }
  };
  return (
    <section className="panel editor-form">
      <h2>{initial ? `New version of ${initial.name}` : "Create prompt"}</h2>
      {!initial && (
        <>
          <label>
            Name
            <input required value={name} onChange={(event) => setName(event.target.value)} />
          </label>
          <label>
            Description
            <input value={description} onChange={(event) => setDescription(event.target.value)} />
          </label>
        </>
      )}
      {messages.map((message, index) => (
        <fieldset className="variant-editor" key={`${message.role}-${message.content}`}>
          <legend>Message {index + 1}</legend>
          <label>
            Role
            <select
              value={message.role}
              onChange={(event) =>
                setMessages(
                  messages.map((item, i) =>
                    i === index
                      ? { ...item, role: event.target.value as PromptMessage["role"] }
                      : item,
                  ),
                )
              }
            >
              <option value="system">system</option>
              <option value="user">user</option>
              <option value="assistant">assistant</option>
            </select>
          </label>
          <JsonField
            label="Content"
            value={message.content}
            onChange={(content) =>
              setMessages(messages.map((item, i) => (i === index ? { ...item, content } : item)))
            }
          />
          <button
            type="button"
            className="button"
            disabled={messages.length === 1}
            onClick={() => setMessages(messages.filter((_, i) => i !== index))}
          >
            Remove message
          </button>
        </fieldset>
      ))}
      <button
        type="button"
        className="button"
        onClick={() => setMessages([...messages, { role: "user", content: "" }])}
      >
        Add message
      </button>
      <label>
        Version notes
        <input value={notes} onChange={(event) => setNotes(event.target.value)} />
      </label>
      <p className="muted">Variables: {variables(messages).join(", ") || "none"}</p>
      {error && (
        <p role="alert" className="form-error">
          {error}
        </p>
      )}
      <button type="button" className="button primary" onClick={() => void save()}>
        Save prompt
      </button>
    </section>
  );
}
export function VersionDiff({ left, right }: { left: PromptVersion; right: PromptVersion }) {
  return (
    <section className="panel">
      <h2>
        Version {left.version} → {right.version}
      </h2>
      <div className="table-scroll">
        <table>
          <caption className="sr-only">Prompt version diff</caption>
          <thead>
            <tr>
              <th>Message</th>
              <th>Previous</th>
              <th>Current</th>
            </tr>
          </thead>
          <tbody>
            {Array.from(
              { length: Math.max(left.messages.length, right.messages.length) },
              (_, index) => (
                <tr
                  key={`${left.messages[index]?.role ?? "missing"}-${left.messages[index]?.content ?? "missing"}`}
                >
                  <th>{index + 1}</th>
                  <td>{left.messages[index]?.content ?? "(missing)"}</td>
                  <td>{right.messages[index]?.content ?? "(missing)"}</td>
                </tr>
              ),
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
