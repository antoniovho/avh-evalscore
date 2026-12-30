import { Link } from "@tanstack/react-router";
import {
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import type { Leaderboard as LeaderboardData } from "../../api/generated/models";
import { money, percent } from "../runs/format";
import { delta, paretoPoints } from "./statistics";
import { ToolConfusion } from "./tool-confusion";

export function Leaderboard({ data }: { data: LeaderboardData }) {
  const points = paretoPoints(data.entries);
  return (
    <div className="analysis-stack">
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Leaderboard</h2>
            <p className="muted">
              Rating source: {data.ratingSource} · {percent(data.confidenceLevel)} confidence ·{" "}
              {data.bootstrapResamples} bootstrap resamples. Scores are case-weighted; errors count
              against pass rates.
            </p>
          </div>
        </div>
        <div className="table-scroll">
          <table>
            <caption className="sr-only">Variant leaderboard</caption>
            <thead>
              <tr>
                <th>Rank / variant</th>
                <th>Status</th>
                <th>Score [CI]</th>
                <th>Pass rate</th>
                <th>
                  pass@{data.k} / pass^{data.k}
                </th>
                <th>Mean target cost</th>
                <th>Latency p50 / p95</th>
                <th>Elo</th>
                <th>W / L / T</th>
                <th>Pareto</th>
              </tr>
            </thead>
            <tbody>
              {data.entries.map((entry) => (
                <tr key={entry.runId}>
                  <td>
                    {entry.rank}.{" "}
                    <Link to="/runs/$runId" params={{ runId: entry.runId }}>
                      {entry.variant}
                    </Link>
                    {entry.variant === data.baselineVariant && <small> · baseline</small>}
                  </td>
                  <td>
                    {entry.runStatus}
                    <small>
                      {entry.attempts.errored} errors / {entry.attempts.total} attempts
                    </small>
                  </td>
                  <td>
                    {entry.score
                      ? `${percent(entry.score.mean)} [${percent(entry.score.lower)}, ${percent(entry.score.upper)}]`
                      : "—"}
                  </td>
                  <td>{percent(entry.passRate)}</td>
                  <td>
                    {percent(entry.passAtK)} / {percent(entry.passHatK)}
                  </td>
                  <td>{money(entry.meanCostUsd)}</td>
                  <td>
                    {entry.latencyMs
                      ? `${entry.latencyMs.p50.toFixed(0)} / ${entry.latencyMs.p95.toFixed(0)} ms`
                      : "—"}
                  </td>
                  <td>{entry.elo?.toFixed(1) ?? "—"}</td>
                  <td>
                    {entry.wins} / {entry.losses} / {entry.ties}
                  </td>
                  <td>{entry.pareto ? "Frontier" : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel chart-panel" aria-label="Quality cost Pareto plot">
        <h2>Quality, cost and latency</h2>
        <p className="muted">
          Bubble area represents p50 latency. Green marks the backend's Pareto frontier.
          {data.entries.length - points.length} variants omitted because score, cost or latency is
          unknown. Known costs may cover only some attempts; they are not a complete billing total.
        </p>
        {points.length ? (
          <ResponsiveContainer width="100%" height={300}>
            <ScatterChart margin={{ top: 20, right: 24, bottom: 30, left: 12 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis
                type="number"
                dataKey="cost"
                name="Mean target cost"
                unit=" USD"
                label={{ value: "Mean target cost (USD)", position: "bottom" }}
              />
              <YAxis type="number" dataKey="quality" name="Mean score" unit="%" domain={[0, 100]} />
              <ZAxis
                type="number"
                dataKey="latency"
                name="p50 latency"
                unit=" ms"
                range={[50, 450]}
              />
              <Tooltip cursor={{ strokeDasharray: "3 3" }} />
              <Scatter name="Variants" data={points}>
                {points.map((point) => (
                  <Cell key={point.variant} fill={point.pareto ? "#3d7857" : "#b88a47"} />
                ))}
              </Scatter>
            </ScatterChart>
          </ResponsiveContainer>
        ) : (
          <p>
            No variants have all three dimensions available. See the table for known statistics.
          </p>
        )}
        <div className="plot-legend">
          {points.map((point) => (
            <span key={point.variant}>
              {point.variant}: {percent(point.quality / 100)}, {money(point.cost)},{" "}
              {point.latency.toFixed(0)} ms
            </span>
          ))}
        </div>
      </section>
      <section className="panel editor-form">
        <h2>Metric estimates and paired significance</h2>
        {data.entries.map((entry) => (
          <details key={entry.runId}>
            <summary>{entry.variant}</summary>
            {entry.comparison ? (
              <p>
                Δ score {delta(entry.comparison.scoreDelta)}; interval [
                {delta(entry.comparison.lower)}, {delta(entry.comparison.upper)}]; p ={" "}
                {entry.comparison.pValue?.toFixed(4) ?? "—"}; {entry.comparison.sharedCases} shared
                cases.
                {entry.comparison.sharedCases === 0
                  ? " Insufficient paired data."
                  : entry.comparison.significant
                    ? " Interval excludes zero."
                    : " No significant difference detected."}
              </p>
            ) : (
              <p>
                {entry.variant === data.baselineVariant
                  ? "Baseline reference; no paired comparison."
                  : "Paired comparison unavailable: baseline or candidate statistics are missing."}
              </p>
            )}
            <div className="table-scroll">
              <table>
                <caption className="sr-only">{entry.variant} metric estimates</caption>
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Mean [CI]</th>
                  </tr>
                </thead>
                <tbody>
                  {entry.metrics.map((metric) => (
                    <tr key={metric.metricId}>
                      <td>{metric.metricId}</td>
                      <td>
                        {percent(metric.mean)} [{percent(metric.lower)}, {percent(metric.upper)}]
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        ))}
      </section>
      <ToolConfusion entries={data.entries} />
    </div>
  );
}
