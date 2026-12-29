import { useState } from "react";
import type { LeaderboardEntry } from "../../api/generated/models";
export function ToolConfusion({ entries }: { entries: LeaderboardEntry[] }) {
  const [selected, setSelected] = useState(entries[0]?.runId ?? "");
  const [filter, setFilter] = useState("");
  const entry = entries.find((item) => item.runId === selected) ?? entries[0];
  const records = entry?.toolConfusion ?? [];
  const expected = [...new Set(records.map((item) => item.expected ?? "(extra call)"))]
    .filter((tool) => tool.toLowerCase().includes(filter.toLowerCase()))
    .slice(0, 30);
  const chosen = [...new Set(records.map((item) => item.chosen ?? "(missing call)"))].slice(0, 30);
  return (
    <section className="panel editor-form">
      <h2>Tool confusion matrix</h2>
      <div className="form-grid">
        <label>
          Tool variant
          <select value={entry?.runId ?? ""} onChange={(event) => setSelected(event.target.value)}>
            {entries.map((item) => (
              <option key={item.runId} value={item.runId}>
                {item.variant}
              </option>
            ))}
          </select>
        </label>
        <label>
          Filter expected tool
          <input value={filter} onChange={(event) => setFilter(event.target.value)} />
        </label>
      </div>
      <p className="muted">
        Rows: expected tool. Columns: chosen tool. At most 30 rows and columns are shown; the full
        nonzero counts are available below.
      </p>
      {!records.length ? (
        <p>No expected tool-call evidence for this variant.</p>
      ) : (
        <>
          <div className="table-scroll">
            <table>
              <caption className="sr-only">Tool confusion</caption>
              <thead>
                <tr>
                  <th>Expected / chosen</th>
                  {chosen.map((tool) => (
                    <th key={tool}>{tool}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {expected.map((tool) => (
                  <tr key={tool}>
                    <th>{tool}</th>
                    {chosen.map((actual) => {
                      const count = records
                        .filter(
                          (item) =>
                            (item.expected ?? "(extra call)") === tool &&
                            (item.chosen ?? "(missing call)") === actual,
                        )
                        .reduce((sum, item) => sum + item.count, 0);
                      return (
                        <td key={actual} className={count ? "heat-present" : ""}>
                          {count}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <details>
            <summary>All nonzero counts ({records.length})</summary>
            <ul>
              {records.map((item) => (
                <li key={JSON.stringify([item.expected, item.chosen])}>
                  {item.expected ?? "(extra call)"} → {item.chosen ?? "(missing call)"}:{" "}
                  {item.count}
                </li>
              ))}
            </ul>
          </details>
        </>
      )}
    </section>
  );
}
