import type { MetricConfiguration, MetricDefinition } from "../../api/generated/models";
import { JsonField } from "../../components/json-field";

export type MetricDraft = Omit<MetricConfiguration, "params"> & {
  paramsText: string;
  rowId: string;
};

export function ScorecardEditor({
  catalog,
  metrics,
  onChange,
}: {
  catalog: MetricDefinition[];
  metrics: MetricDraft[];
  onChange: (metrics: MetricDraft[]) => void;
}) {
  const update = (index: number, patch: Partial<MetricDraft>) =>
    onChange(metrics.map((metric, i) => (i === index ? { ...metric, ...patch } : metric)));
  return (
    <fieldset>
      <legend>Scorecard</legend>
      <p className="muted">
        Choose metrics from the service catalog. Each metric has its own threshold; weights affect
        the aggregate score.
      </p>
      {metrics.map((metric, index) => {
        const definition = catalog.find((item) => item.kind === metric.kind);
        return (
          <section className="metric-edit" key={metric.rowId}>
            <div className="form-grid">
              <label>
                Metric
                <select
                  aria-label={`Metric ${index + 1}`}
                  value={metric.kind}
                  onChange={(event) =>
                    update(index, {
                      kind: event.target.value as MetricConfiguration["kind"],
                      paramsText: "{}",
                    })
                  }
                >
                  {catalog.map((item) => (
                    <option key={item.kind} value={item.kind}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Identifier
                <input
                  required
                  value={metric.id}
                  onChange={(event) => update(index, { id: event.target.value })}
                />
              </label>
              <label>
                Threshold
                <input
                  type="number"
                  required
                  min="0"
                  max="1"
                  step="0.01"
                  value={metric.threshold}
                  onChange={(event) => update(index, { threshold: event.target.valueAsNumber })}
                />
              </label>
              <label>
                Weight
                <input
                  type="number"
                  required
                  min="0.001"
                  step="any"
                  value={metric.weight}
                  onChange={(event) => update(index, { weight: event.target.valueAsNumber })}
                />
              </label>
            </div>
            <p className="muted">{definition?.description}</p>
            <p className="muted">
              {definition?.requiresJudge ? "Requires a judge." : "Deterministic metric."}{" "}
              {definition?.caseRequirements
                .map((item) => `${item.caseKind}: ${item.requiredFields.join(", ")}`)
                .join(" · ")}
            </p>
            {!!definition?.parameters.length && (
              <>
                <ul className="parameter-list">
                  {definition.parameters.map((parameter) => (
                    <li key={parameter.name}>
                      <strong>{parameter.name}</strong> ({parameter.type.toLowerCase()}
                      {parameter.isRequired ? ", required" : ", optional"}) —{" "}
                      {parameter.description}
                    </li>
                  ))}
                </ul>
                <JsonField
                  label={`Parameters for metric ${index + 1}`}
                  value={metric.paramsText}
                  onChange={(paramsText) => update(index, { paramsText })}
                />
              </>
            )}
            <button
              type="button"
              className="button"
              onClick={() => onChange(metrics.filter((_, i) => i !== index))}
            >
              Remove metric {index + 1}
            </button>
          </section>
        );
      })}
      <button
        type="button"
        className="button"
        disabled={!catalog.length || metrics.length >= 100}
        onClick={() => {
          const kind = catalog[0]?.kind;
          if (kind)
            onChange([
              ...metrics,
              {
                id: `metric-${crypto.randomUUID().slice(0, 8)}`,
                kind,
                threshold: 0.7,
                weight: 1,
                paramsText: "{}",
                rowId: crypto.randomUUID(),
              },
            ]);
        }}
      >
        Add metric
      </button>
    </fieldset>
  );
}
