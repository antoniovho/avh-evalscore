import { Link } from "@tanstack/react-router";
import { useState } from "react";
import type { RunComparison } from "../../api/generated/models";
import { Pager } from "../../components/pager";
import { delta } from "../experiments/statistics";
import { money, percent } from "../runs/format";
export function ComparisonView({ data }: { data: RunComparison }) {
  const [change, setChange] = useState("");
  const [offset, setOffset] = useState(0);
  const cases = data.cases.filter((item) => !change || item.change === change);
  const significance = data.significance;
  return (
    <div className="analysis-stack">
      <p>
        Baseline{" "}
        <Link to="/runs/$runId" params={{ runId: data.baselineRunId }}>
          {data.baselineRunId.slice(0, 8)}
        </Link>{" "}
        → candidate{" "}
        <Link to="/runs/$runId" params={{ runId: data.runId }}>
          {data.runId.slice(0, 8)}
        </Link>
      </p>
      <section className="panel editor-form">
        <h2>Comparison summary</h2>
        <p>
          {data.regressions} regressions · {data.improvements} improvements. Deltas are candidate
          minus baseline.
        </p>
        <div className="table-scroll">
          <table>
            <caption className="sr-only">Run comparison statistics</caption>
            <thead>
              <tr>
                <th>Measure</th>
                <th>Baseline</th>
                <th>Candidate</th>
                <th>Delta</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th>Pass rate</th>
                <td>{percent(data.summary.baseline.passRate)}</td>
                <td>{percent(data.summary.candidate.passRate)}</td>
                <td>{delta(data.summary.passRateDelta)}</td>
              </tr>
              <tr>
                <th>Mean score</th>
                <td>{percent(data.summary.baseline.meanScore)}</td>
                <td>{percent(data.summary.candidate.meanScore)}</td>
                <td>{delta(data.summary.scoreDelta)}</td>
              </tr>
              <tr>
                <th>Reported target cost</th>
                <td>{money(data.summary.baseline.totalCostUsd)}</td>
                <td>{money(data.summary.candidate.totalCostUsd)}</td>
                <td>{percent(data.summary.costIncrease)} relative</td>
              </tr>
              <tr>
                <th>Errors / attempts</th>
                <td>
                  {data.summary.baseline.attempts.errored} / {data.summary.baseline.attempts.total}
                </td>
                <td>
                  {data.summary.candidate.attempts.errored} /{" "}
                  {data.summary.candidate.attempts.total}
                </td>
                <td>—</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p>
          Paired bootstrap: {significance.sharedCases} shared cases; Δ{" "}
          {delta(significance.scoreDelta)}, 95% interval [{delta(significance.lower)},{" "}
          {delta(significance.upper)}], p = {significance.pValue?.toFixed(4) ?? "—"}.
          {significance.sharedCases === 0
            ? " Insufficient paired data."
            : significance.significant
              ? " Interval excludes zero."
              : " No significant difference detected."}
        </p>
      </section>
      <section className="panel editor-form">
        <h2>Policy gate</h2>
        {data.gate ? (
          <>
            <p className="gate-verdict" role="status">
              Verdict: {data.gate.verdict}
            </p>
            <div className="table-scroll">
              <table>
                <caption className="sr-only">Gate checks</caption>
                <thead>
                  <tr>
                    <th>Rule</th>
                    <th>Status</th>
                    <th>Actual / limit</th>
                    <th>Detail</th>
                  </tr>
                </thead>
                <tbody>
                  {data.gate.checks.map((check) => (
                    <tr key={check.rule + (check.metricId ?? "")}>
                      <td>
                        {check.rule} {check.metricId}
                      </td>
                      <td>{check.status}</td>
                      <td>
                        {check.actual ?? "—"} / {check.limit ?? "—"}
                      </td>
                      <td>{check.detail}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <p>No gate policy is configured. A missing verdict does not imply a pass.</p>
        )}
      </section>
      <section className="panel editor-form">
        <h2>Metric deltas</h2>
        <div className="table-scroll">
          <table>
            <caption className="sr-only">Metric comparison</caption>
            <thead>
              <tr>
                <th>Metric</th>
                <th>Baseline score</th>
                <th>Candidate score</th>
                <th>Delta</th>
                <th>Pass rate baseline / candidate</th>
              </tr>
            </thead>
            <tbody>
              {data.metrics.map((metric) => (
                <tr key={metric.metricId}>
                  <td>
                    {metric.metricId}
                    <small>{metric.kind}</small>
                  </td>
                  <td>{percent(metric.baselineMean)}</td>
                  <td>{percent(metric.candidateMean)}</td>
                  <td>{delta(metric.delta)}</td>
                  <td>
                    {percent(metric.baselinePassRate)} / {percent(metric.candidatePassRate)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel editor-form">
        <h2>Case changes</h2>
        <p className="muted">
          The API returns at most 10,000 case changes, prioritizing regressions and improvements.
          Summary counts cover all cases.
        </p>
        <label>
          Change filter
          <select
            value={change}
            onChange={(event) => {
              setChange(event.target.value);
              setOffset(0);
            }}
          >
            <option value="">All changes</option>
            {["REGRESSION", "IMPROVEMENT", "REMOVED", "ADDED", "UNCHANGED"].map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <div className="table-scroll">
          <table>
            <caption className="sr-only">Case changes</caption>
            <thead>
              <tr>
                <th>Case</th>
                <th>Change</th>
                <th>Baseline</th>
                <th>Candidate</th>
                <th>Delta</th>
              </tr>
            </thead>
            <tbody>
              {cases.slice(offset, offset + 20).map((item) => (
                <tr key={item.caseId}>
                  <td title={item.caseId}>{item.caseId.slice(0, 8)}</td>
                  <td>{item.change}</td>
                  <td>{percent(item.baselineScore)}</td>
                  <td>{percent(item.candidateScore)}</td>
                  <td>{delta(item.delta)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!cases.length && <p>No matching case changes.</p>}
        <Pager offset={offset} total={cases.length} limit={20} busy={false} onChange={setOffset} />
      </section>
    </div>
  );
}
