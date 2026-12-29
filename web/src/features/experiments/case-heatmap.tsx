import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import { listEvaluationRunResults } from "../../api/generated/client";
import type { EvaluationResult, ExperimentVariant } from "../../api/generated/models";
import { DataState } from "../../components/data-state";
import { Pager } from "../../components/pager";
import { percent } from "../runs/format";
import { caseScores } from "./statistics";

export async function loadCaseScores(runId: string, signal: AbortSignal) {
  const results: EvaluationResult[] = [];
  let total = 0;
  do {
    const page = await listEvaluationRunResults(
      runId,
      { offset: results.length, limit: 100 },
      { signal },
    );
    total = page.pagination.total;
    if (!page.data.length && results.length < total)
      throw new Error("Result pagination ended before all attempts were returned.");
    results.push(...page.data);
  } while (results.length < total);
  return caseScores(results);
}
export function CaseHeatmap({
  experimentId,
  variants,
}: {
  experimentId: string;
  variants: ExperimentVariant[];
}) {
  const [enabled, setEnabled] = useState(false);
  const [offset, setOffset] = useState(0);
  const query = useQuery({
    queryKey: ["experiment-case-heatmap", experimentId, variants.map((item) => item.runId)],
    enabled,
    queryFn: async ({ signal }) =>
      Promise.all(
        variants.map(async (variant) => ({
          ...variant,
          cases: await loadCaseScores(variant.runId, signal),
        })),
      ),
  });
  const ids = [...new Set(query.data?.flatMap((item) => [...item.cases.keys()]) ?? [])].sort();
  return (
    <section className="panel editor-form case-heatmap">
      <h2>Variant × case heatmap</h2>
      <p className="muted">
        Mean score of scored attempts; ERROR attempts are counted separately. Missing cases are not
        zero. Loading retrieves every page of results for each variant.
      </p>
      {!enabled && (
        <button className="button" type="button" onClick={() => setEnabled(true)}>
          Load case heatmap
        </button>
      )}
      {enabled && (
        <DataState
          pending={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
        />
      )}
      {query.data && (
        <>
          <div className="table-scroll">
            <table>
              <caption className="sr-only">Variant case heatmap</caption>
              <thead>
                <tr>
                  <th>Case</th>
                  {variants.map((item) => (
                    <th key={item.runId}>
                      <Link to="/runs/$runId" params={{ runId: item.runId }}>
                        {item.name}
                      </Link>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {ids.slice(offset, offset + 20).map((id) => (
                  <tr key={id}>
                    <th title={id}>{id.slice(0, 8)}</th>
                    {query.data.map((variant) => {
                      const cell = variant.cases.get(id);
                      return (
                        <td
                          key={variant.runId}
                          className={cell?.score != null ? "heat-present" : ""}
                          style={
                            cell?.score != null
                              ? { backgroundColor: `rgb(95 145 79 / ${0.08 + cell.score * 0.3})` }
                              : undefined
                          }
                        >
                          {percent(cell?.score)}
                          {cell ? (
                            <small>
                              {cell.attempts} attempts · {cell.errors} errors
                            </small>
                          ) : (
                            <small>No attempts</small>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!ids.length && <p>No result attempts.</p>}
          <Pager
            offset={offset}
            total={ids.length}
            limit={20}
            busy={query.isFetching}
            onChange={setOffset}
          />
        </>
      )}
    </section>
  );
}
