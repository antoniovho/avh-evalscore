import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import {
  createExperiment,
  useGetEvaluation,
  useListEvaluationCases,
  useListEvaluations,
} from "../../api/generated/client";
import type { Evaluation } from "../../api/generated/models";
import { DataState } from "../../components/data-state";
import { Pager } from "../../components/pager";
import { explainError } from "../evaluations/validation";
import { parseExperiment } from "./statistics";
import { type VariantDraft, VariantEditor, variantDraft, variantRequest } from "./variant-editor";

export function ExperimentForm() {
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [evaluationId, setEvaluationId] = useState("");
  const suites = useListEvaluations({ name: search || undefined, offset, limit: 10 });
  const suite = useGetEvaluation(evaluationId, { query: { enabled: !!evaluationId } });
  return (
    <>
      <section className="panel editor-form">
        <h2>1. Choose a suite</h2>
        <label>
          Find evaluation
          <input
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setOffset(0);
            }}
          />
        </label>
        <DataState
          pending={suites.isPending}
          error={suites.error}
          retry={() => void suites.refetch()}
        />
        <label>
          Evaluation
          <select
            aria-label="Evaluation"
            value={evaluationId}
            onChange={(event) => setEvaluationId(event.target.value)}
          >
            <option value="">Select an evaluation</option>
            {evaluationId && !suites.data?.data.some((item) => item.id === evaluationId) && (
              <option value={evaluationId}>{suite.data?.name ?? evaluationId}</option>
            )}
            {suites.data?.data.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <Pager
          offset={offset}
          total={suites.data?.pagination.total ?? 0}
          busy={suites.isFetching}
          onChange={setOffset}
        />
      </section>
      {evaluationId && (
        <DataState
          pending={suite.isPending}
          error={suite.error}
          retry={() => void suite.refetch()}
        />
      )}
      {suite.data && <VariantForm key={suite.data.id} evaluation={suite.data} />}
    </>
  );
}

function VariantForm({ evaluation }: { evaluation: Evaluation }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [repetitions, setRepetitions] = useState(Math.min(evaluation.repetitions, 10));
  const [variants, setVariants] = useState<VariantDraft[]>(() => [
    variantDraft("baseline", evaluation.target),
    variantDraft("candidate", evaluation.target),
  ]);
  const [baseline, setBaseline] = useState(variants[0].id);
  const [arena, setArena] = useState(false);
  const [criteria, setCriteria] = useState("");
  const [review, setReview] = useState(false);
  const cases = useListEvaluationCases(evaluation.id, { limit: 1 });
  const client = useQueryClient();
  const navigate = useNavigate();
  const action = useMutation({
    mutationFn: async () => {
      const request = parseExperiment({
        name: name.trim(),
        description,
        evaluationId: evaluation.id,
        repetitions,
        variants: variants.map(variantRequest),
        baselineVariant: variants.find((item) => item.id === baseline)?.name.trim(),
        ...(arena ? { arena: { criteria: criteria.trim() } } : {}),
      });
      if (!review) {
        setReview(true);
        return;
      }
      const experiment = await createExperiment(request);
      await client.invalidateQueries({ queryKey: ["/v1/experiments"] });
      await navigate({ to: "/experiments/$experimentId", params: { experimentId: experiment.id } });
    },
  });
  return (
    <form
      className="editor-form"
      onSubmit={(event) => {
        event.preventDefault();
        action.mutate();
      }}
    >
      <fieldset disabled={action.isPending || review}>
        <legend>2. Define variants</legend>
        <div className="form-grid">
          <label>
            Experiment name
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
          <label>
            Repetitions
            <input
              type="number"
              required
              min={1}
              max={10}
              value={repetitions}
              onChange={(event) => setRepetitions(event.target.valueAsNumber)}
            />
          </label>
          <label>
            Baseline variant
            <select value={baseline} onChange={(event) => setBaseline(event.target.value)}>
              {variants.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name || "Unnamed"}
                </option>
              ))}
            </select>
          </label>
        </div>
        {variants.map((item) => (
          <VariantEditor
            key={item.id}
            value={item}
            removable={variants.length > 2}
            onChange={(value) =>
              setVariants(variants.map((current) => (current.id === item.id ? value : current)))
            }
            onRemove={() => {
              setVariants(variants.filter((current) => current.id !== item.id));
              if (baseline === item.id)
                setBaseline(variants.find((current) => current.id !== item.id)?.id ?? "");
            }}
          />
        ))}
        <button
          type="button"
          className="button"
          disabled={variants.length >= 10}
          onClick={() =>
            setVariants([
              ...variants,
              variantDraft(`variant-${variants.length + 1}`, evaluation.target),
            ])
          }
        >
          Add variant
        </button>
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={arena}
            disabled={!evaluation.scorecard.judge}
            onChange={(event) => setArena(event.target.checked)}
          />
          Run pairwise arena with the suite judge
        </label>
        {!evaluation.scorecard.judge && (
          <p className="muted">Configure a judge on the suite to enable arena.</p>
        )}
        {arena && (
          <label>
            Arena criteria
            <textarea
              aria-label="Arena criteria"
              required
              maxLength={5000}
              value={criteria}
              onChange={(event) => setCriteria(event.target.value)}
            />
          </label>
        )}
      </fieldset>
      {review && (
        <section className="panel review-summary" aria-label="Experiment review">
          <h2>3. Review execution</h2>
          <p>
            {variants.length} variants × {cases.data?.pagination.total ?? "unknown"} cases ×{" "}
            {repetitions} repetitions.
          </p>
          <p>
            Target attempts:{" "}
            {cases.data ? variants.length * cases.data.pagination.total * repetitions : "unknown"}.
            Scorecard judging{arena ? " and pairwise arena judging" : ""} may add provider calls.
            Dollar cost depends on provider usage and is not known in advance.
          </p>
          <p>
            Baseline: {variants.find((item) => item.id === baseline)?.name}. Creating the experiment
            starts its runs immediately.
          </p>
          <button
            type="button"
            className="button"
            disabled={action.isPending}
            onClick={() => {
              setReview(false);
              action.reset();
            }}
          >
            Back to editing
          </button>
        </section>
      )}
      {action.error && (
        <p role="alert" className="form-error">
          {explainError(action.error)}
        </p>
      )}
      <button type="submit" className="button primary" disabled={action.isPending}>
        {action.isPending ? "Working…" : review ? "Create and run experiment" : "Review experiment"}
      </button>
    </form>
  );
}
