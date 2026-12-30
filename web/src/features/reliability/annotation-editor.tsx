import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import {
  deleteResultAnnotation,
  getResultAnnotation,
  setResultAnnotation,
} from "../../api/generated/client";
import type { Annotation } from "../../api/generated/models";
import { ApiError } from "../../api/transport";
import { DataState } from "../../components/data-state";
import { explainError } from "../evaluations/validation";
import { annotationRequest } from "./annotation";

type Context = { runId: string; evaluationId: string; resultId: string; metricId: string };
export function AnnotationEditor(context: Context) {
  const { runId, resultId, metricId } = context;
  const query = useQuery({
    queryKey: ["human-annotation", runId, resultId, metricId],
    retry: false,
    queryFn: async () => {
      try {
        return await getResultAnnotation(runId, resultId, metricId);
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return null;
        throw error;
      }
    },
  });
  return (
    <section className="editor-form" aria-label={`Human annotation ${metricId}`}>
      <h4>Human annotation · {metricId}</h4>
      <p>
        Labels and scores are independent. Saving replaces the current annotation; it does not
        change judge results.
      </p>
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {query.isSuccess && (
        <AnnotationForm
          key={`${resultId}-${metricId}-${query.data?.updatedAt ?? "new"}`}
          context={context}
          initial={query.data}
        />
      )}
    </section>
  );
}
function AnnotationForm({ context, initial }: { context: Context; initial: Annotation | null }) {
  const { runId, resultId, metricId, evaluationId } = context;
  const [label, setLabel] = useState(
    initial?.passed === true ? "pass" : initial?.passed === false ? "fail" : "",
  );
  const [score, setScore] = useState(initial?.score == null ? "" : String(initial.score));
  const [comment, setComment] = useState(initial?.comment ?? "");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const busy = useRef(false);
  const cache = useQueryClient();
  const change = async (remove: boolean) => {
    if (busy.current) return;
    busy.current = true;
    setPending(true);
    setError("");
    try {
      let saved: Annotation | null = null;
      if (remove) await deleteResultAnnotation(runId, resultId, metricId);
      else
        saved = await setResultAnnotation(
          runId,
          resultId,
          metricId,
          annotationRequest(label, score, comment),
        );
      await Promise.all([
        cache.invalidateQueries({ queryKey: [`/v1/evaluation-runs/${runId}/calibration`] }),
        cache.invalidateQueries({ queryKey: [`/v1/evaluations/${evaluationId}/calibration`] }),
      ]);
      cache.setQueryData(["human-annotation", runId, resultId, metricId], saved);
    } catch (problem) {
      setError(explainError(problem));
    } finally {
      busy.current = false;
      setPending(false);
    }
  };
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void change(false);
      }}
    >
      <fieldset disabled={pending} className="editor-form">
        <p role="status">
          {initial
            ? `Saved annotation · ${new Date(initial.updatedAt).toLocaleString()}`
            : "No current annotation. Deleted annotations are no longer used for calibration."}
        </p>
        <label>
          Human label
          <select value={label} onChange={(event) => setLabel(event.target.value)}>
            <option value="">No label</option>
            <option value="pass">Pass</option>
            <option value="fail">Fail</option>
          </select>
        </label>
        <label>
          Human score
          <input
            type="number"
            min={0}
            max={1}
            step="any"
            value={score}
            onChange={(event) => setScore(event.target.value)}
          />
        </label>
        <label>
          Comment
          <textarea
            maxLength={4000}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
          />
        </label>
        <button type="submit" className="button primary">
          {pending ? "Saving…" : "Save annotation"}
        </button>
        {initial && (
          <button
            type="button"
            className="button"
            onClick={() => {
              if (
                window.confirm("Delete this human annotation? It will be removed from calibration.")
              )
                void change(true);
            }}
          >
            Delete annotation
          </button>
        )}
      </fieldset>
      {error && (
        <p role="alert" className="form-error">
          {error}
        </p>
      )}
    </form>
  );
}
