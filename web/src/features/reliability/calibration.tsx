import type { MetricCalibration } from "../../api/generated/models";
import { percent } from "../runs/format";

export function Calibration({ metrics }: { metrics: MetricCalibration[] }) {
  return (
    <div className="analysis-stack">
      <section className="panel editor-form">
        <h2>Interpreting calibration</h2>
        <p>
          Human labels are the reference; judge verdicts are predictions. Score-only annotations
          contribute to rank correlation, not pass/fail agreement. Judge errors are excluded, never
          treated as failed labels.
        </p>
        <p>
          — means unavailable (no pairs, too few scores or no variance). Suggested thresholds are
          advisory and do not update the scorecard or historical results.
        </p>
      </section>
      {!metrics.length && <p>No metrics are available for this scorecard.</p>}
      {metrics.map((metric) => (
        <section
          key={metric.metricId}
          className="panel editor-form"
          aria-label={`Calibration ${metric.metricId}`}
        >
          <h2>{metric.metricId}</h2>
          <p>
            {metric.annotations} annotations · {metric.labeledPairs} labeled pairs ·{" "}
            {metric.scoredPairs} scored pairs · {metric.excluded} excluded (judge score unavailable)
          </p>
          {!metric.annotations && (
            <p>No human annotations yet. Open a completed run and annotate a result metric.</p>
          )}
          <dl className="summary-grid">
            <div>
              <dt>Agreement</dt>
              <dd>{percent(metric.agreement)}</dd>
            </div>
            <div>
              <dt>Cohen κ</dt>
              <dd>{metric.cohenKappa?.toFixed(3) ?? "—"}</dd>
            </div>
            <div>
              <dt>Spearman ρ</dt>
              <dd>{metric.spearman?.toFixed(3) ?? "—"}</dd>
            </div>
            <div>
              <dt>Suggested threshold</dt>
              <dd>{metric.suggestedThreshold ?? "—"}</dd>
            </div>
            <div>
              <dt>Agreement at suggestion</dt>
              <dd>{percent(metric.suggestedAgreement)}</dd>
            </div>
          </dl>
          <div className="table-scroll">
            <table>
              <caption>Human reference × judge prediction</caption>
              <thead>
                <tr>
                  <th scope="col">Human label</th>
                  <th scope="col">Judge pass</th>
                  <th scope="col">Judge fail</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <th scope="row">Human pass</th>
                  <td>{metric.confusion.truePositive} (true positive)</td>
                  <td>{metric.confusion.falseNegative} (false negative)</td>
                </tr>
                <tr>
                  <th scope="row">Human fail</th>
                  <td>{metric.confusion.falsePositive} (false positive)</td>
                  <td>{metric.confusion.trueNegative} (true negative)</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      ))}
    </div>
  );
}
