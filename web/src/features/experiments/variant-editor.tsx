import { useId } from "react";
import { useListTargetProfileModels, useListTargetProfiles } from "../../api/generated/client";
import type { TargetConfiguration, TargetKind } from "../../api/generated/models";
import { JsonField } from "../../components/json-field";

export interface VariantDraft {
  id: string;
  name: string;
  kind: TargetKind;
  profile: string;
  model: string;
  options: string;
}
export function variantDraft(name: string, target: TargetConfiguration): VariantDraft {
  const { kind, profile, ...rest } = target;
  const { model = "", ...options } = rest as { model?: string; [key: string]: unknown };
  return {
    id: crypto.randomUUID(),
    name,
    kind,
    profile,
    model,
    options: JSON.stringify(options, null, 2),
  };
}
export function variantRequest(variant: VariantDraft) {
  const options: unknown = JSON.parse(variant.options);
  if (!options || typeof options !== "object" || Array.isArray(options))
    throw new Error("Variant options must be a JSON object.");
  return {
    name: variant.name.trim(),
    target: {
      ...(variant.kind === "LITELLM" ? options : {}),
      kind: variant.kind,
      profile: variant.profile,
      ...(variant.kind !== "HTTP" ? { model: variant.model } : {}),
    },
  };
}
export function VariantEditor({
  value,
  onChange,
  onRemove,
  removable,
}: {
  value: VariantDraft;
  onChange: (value: VariantDraft) => void;
  onRemove: () => void;
  removable: boolean;
}) {
  const id = useId();
  const profiles = useListTargetProfiles();
  const models = useListTargetProfileModels(value.kind, value.profile, {
    query: { enabled: !!value.profile && value.kind !== "HTTP" },
  });
  return (
    <fieldset className="variant-editor">
      <legend>Variant {value.name || "unnamed"}</legend>
      <div className="form-grid">
        <label>
          Variant name
          <input
            required
            maxLength={100}
            value={value.name}
            onChange={(event) => onChange({ ...value, name: event.target.value })}
          />
        </label>
        <label>
          Target kind
          <select
            value={value.kind}
            onChange={(event) =>
              onChange({
                ...value,
                kind: event.target.value as TargetKind,
                profile: "",
                model: "",
                options: "{}",
              })
            }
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
            value={value.profile}
            onChange={(event) => onChange({ ...value, profile: event.target.value, model: "" })}
          >
            <option value="">Select a profile</option>
            {value.profile &&
              !profiles.data?.data.some(
                (item) => item.name === value.profile && item.kind === value.kind,
              ) && <option value={value.profile}>{value.profile} (not in catalog)</option>}
            {profiles.data?.data
              .filter((item) => item.kind === value.kind)
              .map((item) => (
                <option key={item.name}>{item.name}</option>
              ))}
          </select>
        </label>
        {value.kind !== "HTTP" && (
          <label>
            Target model
            <input
              required
              list={id}
              value={value.model}
              onChange={(event) => onChange({ ...value, model: event.target.value })}
            />
            <datalist id={id}>
              {models.data?.models.map((item) => (
                <option key={item.id} value={item.id} />
              ))}
            </datalist>
          </label>
        )}
      </div>
      {(profiles.error || models.error || models.data?.status === "UNAVAILABLE") && (
        <p role="status">Provider discovery unavailable. You can enter a known model ID.</p>
      )}
      {value.kind === "LITELLM" && (
        <details>
          <summary>Prompt, parameters and simulated tools</summary>
          <p className="muted">
            Options use the target contract: parameters, prompt (source, promptId, version), toolset
            and maxAgentTurns. Omit prompt.version to pin the latest at scheduling time.
          </p>
          <JsonField
            label="Variant options"
            value={value.options}
            onChange={(options) => onChange({ ...value, options })}
          />
        </details>
      )}
      <button type="button" className="button" disabled={!removable} onClick={onRemove}>
        Remove variant
      </button>
    </fieldset>
  );
}
