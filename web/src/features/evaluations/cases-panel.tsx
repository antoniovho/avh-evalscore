import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import {
  createEvaluationCase,
  exportEvaluationCases,
  importEvaluationCases,
  scheduleEvaluationCaseRun,
  updateEvaluationCase,
  useListEvaluationCases,
} from "../../api/generated/client";
import type { EvaluationCase } from "../../api/generated/models";
import { DataState } from "../../components/data-state";
import { Pager } from "../../components/pager";
import { CaseForm } from "./case-form";
import { explainError, validateJsonl } from "./validation";

export function CasesPanel({ evaluationId }: { evaluationId: string }) {
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState<EvaluationCase | "new" | null>(null);
  const [message, setMessage] = useState("");
  const query = useListEvaluationCases(evaluationId, { offset, limit: 10 });
  const client = useQueryClient();
  const navigate = useNavigate();
  const action = useMutation({ mutationFn: (operation: () => Promise<void>) => operation() });
  const invalidate = () =>
    client.invalidateQueries({ queryKey: [`/v1/evaluations/${evaluationId}/cases`] });
  if (editing)
    return (
      <CaseForm
        initial={editing === "new" ? undefined : editing}
        onCancel={() => setEditing(null)}
        onSave={async (request) => {
          if (editing === "new") await createEvaluationCase(evaluationId, request);
          else await updateEvaluationCase(evaluationId, editing.id, request);
          await invalidate();
          setEditing(null);
        }}
      />
    );
  return (
    <section className="panel">
      <div className="panel-heading">
        <h2>Cases</h2>
        <div className="actions">
          <button type="button" className="button primary" onClick={() => setEditing("new")}>
            Add case
          </button>
          <label className="button file-upload">
            Import JSONL
            <input
              type="file"
              accept=".jsonl,.ndjson,application/x-ndjson"
              aria-label="Import JSONL"
              disabled={action.isPending}
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (!file) return;
                action.mutate(async () => {
                  if (file.size > 5 * 1024 * 1024) throw new Error("The import exceeds 5 MiB.");
                  const text = await file.text();
                  validateJsonl(text);
                  const result = await importEvaluationCases(
                    evaluationId,
                    new Blob([text], { type: "application/x-ndjson" }),
                  );
                  setMessage(`${result.importedCount} cases imported.`);
                  await invalidate();
                });
              }}
            />
          </label>
          <button
            type="button"
            className="button"
            disabled={action.isPending}
            onClick={() =>
              action.mutate(async () => {
                const response = await exportEvaluationCases(evaluationId, {
                  responseType: "response",
                });
                const url = URL.createObjectURL(await response.blob());
                const link = document.createElement("a");
                link.href = url;
                link.download = `evaluation-${evaluationId}.jsonl`;
                link.click();
                setTimeout(() => URL.revokeObjectURL(url), 1000);
              })
            }
          >
            Export JSONL
          </button>
        </div>
      </div>
      {message && (
        <p role="status" className="notice">
          {message}
        </p>
      )}
      {action.error && (
        <p role="alert" className="form-error">
          {explainError(action.error)}
        </p>
      )}
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {query.data && (
        <>
          <div className="table-scroll">
            <table>
              <caption className="sr-only">Evaluation cases</caption>
              <thead>
                <tr>
                  <th>Case</th>
                  <th>Kind</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {query.data.data.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <span className="case-preview">
                        {"input" in item
                          ? item.input
                          : item.messages.map((message) => message.content).join(" · ")}
                      </span>
                      <small>{item.id}</small>
                    </td>
                    <td>{item.kind}</td>
                    <td>
                      <div className="actions">
                        <button type="button" className="button" onClick={() => setEditing(item)}>
                          Edit case
                        </button>
                        <button
                          type="button"
                          className="button"
                          disabled={action.isPending}
                          onClick={() =>
                            action.mutate(async () => {
                              const run = await scheduleEvaluationCaseRun(evaluationId, item.id);
                              await navigate({ to: "/runs/$runId", params: { runId: run.id } });
                            })
                          }
                        >
                          Run case
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!query.data.data.length && (
            <div className="data-state">No cases yet. Add one or import JSONL to get started.</div>
          )}
          <Pager
            offset={offset}
            total={query.data.pagination.total}
            busy={query.isFetching}
            onChange={setOffset}
          />
        </>
      )}
    </section>
  );
}
