import { createColumnHelper, useTable } from "@tanstack/react-table";
import { useMemo } from "react";
import type { EvaluationResult } from "../../api/generated/models";
import { percent } from "./format";

const columns = createColumnHelper<Record<never, never>, EvaluationResult>();
export function ResultsTable({
  results,
  onSelect,
}: {
  results: EvaluationResult[];
  onSelect: (result: EvaluationResult) => void;
}) {
  const definitions = useMemo(
    () =>
      columns.columns([
        columns.accessor("caseId", {
          header: "Case",
          cell: (info) => <span title={info.getValue()}>{info.getValue().slice(0, 8)}</span>,
        }),
        columns.accessor("attempt", { header: "Attempt" }),
        columns.accessor("status", {
          header: "Status",
          cell: (info) => (
            <span className={`status status-${info.getValue().toLowerCase()}`}>
              {info.getValue()}
            </span>
          ),
        }),
        columns.accessor("score", { header: "Score", cell: (info) => percent(info.getValue()) }),
        columns.accessor("output", {
          header: "Output preview",
          cell: (info) => (
            <span className="case-preview">
              {info.getValue() ?? info.row.original.errorMessage ?? "No output"}
            </span>
          ),
        }),
        columns.display({
          id: "evidence",
          header: "Evidence",
          cell: (info) => (
            <button type="button" className="button" onClick={() => onSelect(info.row.original)}>
              Inspect result
            </button>
          ),
        }),
      ]),
    [onSelect],
  );
  const table = useTable({
    features: {},
    data: results,
    columns: definitions,
    getRowId: (row) => row.id,
  });
  return (
    <div className="table-scroll">
      <table>
        <caption className="sr-only">Result attempts</caption>
        <thead>
          {table.getHeaderGroups().map((group) => (
            <tr key={group.id}>
              {group.headers.map((header) => (
                <th key={header.id}>
                  <table.FlexRender header={header} />
                </th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.map((row) => (
            <tr key={row.id}>
              {row.getAllCells().map((cell) => (
                <td key={cell.id}>
                  <table.FlexRender cell={cell} />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {!results.length && <div className="data-state">No results match these filters.</div>}
    </div>
  );
}
