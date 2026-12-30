import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { createPrompt, createPromptVersion } from "../../api/generated/client";
import type { Prompt, PromptMessage, PromptVersion } from "../../api/generated/models";
import { explainError } from "../evaluations/validation";
import { variables } from "./prompt-utils";
export function PromptEditor({
  initial,
  version,
  onSaved,
}: {
  initial?: Prompt;
  version?: PromptVersion;
  onSaved: (prompt: Prompt) => void;
}) {
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [messages, setMessages] = useState(() =>
    (version?.messages ?? [{ role: "system" as const, content: "" }]).map((message) => ({
      ...message,
      id: crypto.randomUUID(),
    })),
  );
  const saving = useRef(false);
  const [pending, setPending] = useState(false);
  const cache = useQueryClient();
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const save = async () => {
    if (saving.current) return;
    if ((!initial && !name.trim()) || messages.some((message) => !message.content.trim())) {
      setError("Name and message content cannot be blank.");
      return;
    }
    if (variables(messages).length > 100) {
      setError("A prompt cannot use more than 100 variables.");
      return;
    }
    saving.current = true;
    setPending(true);
    setError("");
    try {
      const payload = {
        messages: messages.map(({ role, content }) => ({ role, content })),
        notes,
        origin: "MANUAL" as const,
      };
      let saved: Prompt;
      if (initial) {
        const result = await createPromptVersion(initial.id, payload);
        saved = { ...initial, latestVersion: result.version };
      } else {
        saved = await createPrompt({ name, description, ...payload });
      }
      await cache.invalidateQueries();
      onSaved(saved);
    } catch (problem) {
      setError(explainError(problem));
    } finally {
      saving.current = false;
      setPending(false);
    }
  };
  return (
    <form
      className="panel editor-form"
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <fieldset disabled={pending}>
        <h2>{initial ? `New version of ${initial.name}` : "Create prompt"}</h2>
        {!initial && (
          <>
            <label>
              Name
              <input
                required
                maxLength={255}
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            </label>
            <label>
              Description
              <input
                maxLength={5000}
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
            </label>
          </>
        )}
        {messages.map((message, index) => (
          <fieldset className="variant-editor" key={message.id}>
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
            <label>
              Content
              <textarea
                required
                maxLength={50000}
                value={message.content}
                onChange={(event) =>
                  setMessages(
                    messages.map((item, i) =>
                      i === index ? { ...item, content: event.target.value } : item,
                    ),
                  )
                }
              />
            </label>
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
          disabled={messages.length >= 50}
          onClick={() =>
            setMessages([...messages, { role: "user", content: "", id: crypto.randomUUID() }])
          }
        >
          Add message
        </button>
        <label>
          Version notes
          <input
            maxLength={5000}
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
          />
        </label>
        <p className="muted">Variables: {variables(messages).join(", ") || "none"}</p>
        {error && (
          <p role="alert" className="form-error">
            {error}
          </p>
        )}
        <button type="submit" className="button primary" disabled={pending}>
          {pending ? "Saving…" : "Save prompt"}
        </button>
      </fieldset>
    </form>
  );
}
export function VersionDiff({ left, right }: { left: PromptVersion; right: PromptVersion }) {
  return (
    <section className="panel editor-form">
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
                // biome-ignore lint/suspicious/noArrayIndexKey: Immutable snapshots are compared by message position; rows have no editable state.
                <tr key={`position-${index}`}>
                  <th>
                    {index + 1} ·{" "}
                    {left.messages[index]?.role !== right.messages[index]?.role ||
                    left.messages[index]?.content !== right.messages[index]?.content
                      ? "Changed"
                      : "Unchanged"}
                  </th>
                  <td>
                    <strong>{left.messages[index]?.role}</strong>
                    <pre>{left.messages[index]?.content ?? "(missing)"}</pre>
                  </td>
                  <td>
                    <strong>{right.messages[index]?.role}</strong>
                    <pre>{right.messages[index]?.content ?? "(missing)"}</pre>
                  </td>
                </tr>
              ),
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
