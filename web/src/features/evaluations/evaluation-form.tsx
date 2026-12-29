import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import {
  useListCatalogMetrics,
  useListJudgeProfileModels,
  useListJudgeProfiles,
  useListTargetProfileModels,
  useListTargetProfiles,
} from "../../api/generated/client";
import type { CreateEvaluationRequest, Evaluation, TargetKind } from "../../api/generated/models";
import { DataState } from "../../components/data-state";
import { JsonField } from "../../components/json-field";
import { type MetricDraft, ScorecardEditor } from "./scorecard-editor";
import { explainError, parseEvaluation } from "./validation";

const definitionFields = z.object({
  name: z.string().trim().min(1).max(255),
  description: z.string().max(5000),
  repetitions: z.number().int().min(1).max(100),
  concurrency: z.number().int().min(1).max(20),
});

export function EvaluationForm({
  initial,
  onSave,
}: {
  initial?: Evaluation;
  onSave: (request: CreateEvaluationRequest) => Promise<void>;
}) {
  const {
    register,
    handleSubmit,
    formState: { isSubmitting, errors },
  } = useForm({
    resolver: zodResolver(definitionFields),
    defaultValues: {
      name: initial?.name ?? "",
      description: initial?.description ?? "",
      repetitions: initial?.repetitions ?? 1,
      concurrency: initial?.concurrency ?? 1,
    },
  });
  const [kind, setKind] = useState<TargetKind>(initial?.target.kind ?? "LITELLM");
  const [profile, setProfile] = useState(initial?.target.profile ?? "");
  const [model, setModel] = useState(
    initial && "model" in initial.target ? initial.target.model : "",
  );
  const [judgeProfile, setJudgeProfile] = useState(initial?.scorecard.judge?.profile ?? "");
  const [judgeModel, setJudgeModel] = useState(initial?.scorecard.judge?.model ?? "");
  const [advanced, setAdvanced] = useState(
    JSON.stringify(
      initial?.target.kind === "LITELLM"
        ? Object.fromEntries(
            Object.entries(initial.target).filter(
              ([key]) => !["kind", "profile", "model"].includes(key),
            ),
          )
        : {},
      null,
      2,
    ),
  );
  const [metrics, setMetrics] = useState<MetricDraft[]>(
    initial?.scorecard.metrics.map(({ params, ...metric }) => ({
      ...metric,
      paramsText: JSON.stringify(params, null, 2),
      rowId: crypto.randomUUID(),
    })) ?? [],
  );
  const [error, setError] = useState("");
  const catalog = useListCatalogMetrics();
  const targets = useListTargetProfiles();
  const judges = useListJudgeProfiles();
  const targetModels = useListTargetProfileModels(kind, profile, {
    query: { enabled: !!profile && kind !== "HTTP" },
  });
  const judgeModels = useListJudgeProfileModels(judgeProfile, {
    query: { enabled: !!judgeProfile },
  });
  const submit = handleSubmit(async (values) => {
    setError("");
    try {
      const extras: unknown = JSON.parse(advanced);
      if (!extras || typeof extras !== "object" || Array.isArray(extras))
        throw new Error("Advanced target options must be a JSON object.");
      const request = parseEvaluation(
        {
          ...values,
          target: {
            ...(kind === "LITELLM" ? extras : {}),
            kind,
            profile,
            ...(kind !== "HTTP" ? { model } : {}),
          },
          scorecard: {
            ...(judgeProfile ? { judge: { profile: judgeProfile, model: judgeModel } } : {}),
            metrics: metrics.map(({ paramsText, rowId: _rowId, ...metric }) => ({
              ...metric,
              params: JSON.parse(paramsText),
            })),
          },
        },
        catalog.data?.data ?? [],
      );
      await onSave(request);
    } catch (problem) {
      setError(explainError(problem));
    }
  });
  return (
    <form className="editor-form" onSubmit={submit}>
      {Object.entries(errors).map(([name, field]) => (
        <p role="alert" className="form-error" key={name}>
          {field.message}
        </p>
      ))}
      <fieldset disabled={isSubmitting}>
        <legend>Evaluation definition</legend>
        <div className="form-grid">
          <label>
            Name
            <input required maxLength={255} {...register("name")} />
          </label>
          <label>
            Description
            <input maxLength={5000} {...register("description")} />
          </label>
          <label>
            Repetitions
            <input
              type="number"
              min={1}
              max={100}
              required
              {...register("repetitions", { valueAsNumber: true })}
            />
          </label>
          <label>
            Concurrency
            <input
              type="number"
              min={1}
              max={20}
              required
              {...register("concurrency", { valueAsNumber: true })}
            />
          </label>
        </div>
      </fieldset>
      <fieldset disabled={isSubmitting}>
        <legend>Target</legend>
        <div className="form-grid">
          <label>
            Target kind
            <select
              value={kind}
              onChange={(event) => {
                setKind(event.target.value as TargetKind);
                setProfile("");
                setModel("");
                setAdvanced("{}");
              }}
            >
              <option>LITELLM</option>
              <option>HTTP</option>
              <option>AILLM_RUNTIME</option>
            </select>
          </label>
          <label>
            Target profile
            <select
              required
              value={profile}
              onChange={(event) => {
                setProfile(event.target.value);
                setModel("");
              }}
            >
              <option value="">Select a profile</option>
              {profile &&
                !targets.data?.data.some((item) => item.name === profile && item.kind === kind) && (
                  <option value={profile}>{profile} (not in catalog)</option>
                )}
              {targets.data?.data
                .filter((item) => item.kind === kind)
                .map((item) => (
                  <option key={item.name}>{item.name}</option>
                ))}
            </select>
          </label>
          {kind !== "HTTP" && (
            <label>
              Target model
              <input
                required
                list="target-model-options"
                value={model}
                onChange={(event) => setModel(event.target.value)}
              />
              <datalist id="target-model-options">
                {targetModels.data?.models.map((item) => (
                  <option key={item.id} value={item.id} />
                ))}
              </datalist>
            </label>
          )}
        </div>
        {(targets.error || targetModels.error || targetModels.data?.status === "UNAVAILABLE") && (
          <p role="status" className="muted">
            Target discovery is unavailable. Check the configured provider; a known model ID can be
            entered manually.
          </p>
        )}
        {kind === "LITELLM" && (
          <details>
            <summary>
              Advanced target options (parameters, prompt reference, simulated tools)
            </summary>
            <JsonField label="Advanced target options" value={advanced} onChange={setAdvanced} />
          </details>
        )}
      </fieldset>
      <fieldset disabled={isSubmitting}>
        <legend>Judge (when required by the scorecard)</legend>
        <div className="form-grid">
          <label>
            Judge profile
            <select
              value={judgeProfile}
              onChange={(event) => {
                setJudgeProfile(event.target.value);
                setJudgeModel("");
              }}
            >
              <option value="">No judge</option>
              {judgeProfile && !judges.data?.data.some((item) => item.name === judgeProfile) && (
                <option value={judgeProfile}>{judgeProfile} (not in catalog)</option>
              )}
              {judges.data?.data.map((item) => (
                <option key={item.name}>{item.name}</option>
              ))}
            </select>
          </label>
          {judgeProfile && (
            <label>
              Judge model
              <input
                required
                list="judge-model-options"
                value={judgeModel}
                onChange={(event) => setJudgeModel(event.target.value)}
              />
              <datalist id="judge-model-options">
                {judgeModels.data?.models.map((item) => (
                  <option key={item.id} value={item.id} />
                ))}
              </datalist>
            </label>
          )}
        </div>
        {(judges.error || judgeModels.error || judgeModels.data?.status === "UNAVAILABLE") && (
          <p className="muted" role="status">
            Judge discovery is unavailable. A known model ID can be entered manually.
          </p>
        )}
      </fieldset>
      <DataState
        pending={catalog.isPending}
        error={catalog.error}
        retry={() => void catalog.refetch()}
      />
      {catalog.data && (
        <ScorecardEditor catalog={catalog.data.data} metrics={metrics} onChange={setMetrics} />
      )}
      <div aria-live="polite">
        {error && (
          <p role="alert" className="form-error">
            {error}
          </p>
        )}
      </div>
      <button
        type="submit"
        className="button primary"
        disabled={isSubmitting || !catalog.data || !metrics.length}
      >
        {isSubmitting ? "Saving…" : "Save evaluation"}
      </button>
    </form>
  );
}
