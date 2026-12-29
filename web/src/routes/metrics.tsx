import { createFileRoute } from "@tanstack/react-router";
import { Search } from "lucide-react";
import { useState } from "react";
import { useListCatalogMetrics } from "../api/generated/client";
import { DataState } from "../components/data-state";

export const Route = createFileRoute("/metrics")({ component: Metrics });

function Metrics() {
  const [search, setSearch] = useState("");
  const query = useListCatalogMetrics();
  const metrics = query.data?.data.filter((metric) =>
    `${metric.name} ${metric.family} ${metric.description}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">MEASURE WHAT MATTERS</span>
          <h1>Metric catalog</h1>
          <p>Explore the metrics available to build your scorecards.</p>
        </div>
      </div>
      <label className="search">
        <Search size={18} />
        <span className="sr-only">Search metrics</span>
        <input
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search by name, family or description…"
        />
      </label>
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      <div className="metric-grid">
        {metrics?.map((metric) => (
          <article className="metric-card" key={metric.kind}>
            <div className="metric-card-top">
              <span className="eyebrow">{metric.family.replaceAll("_", " ")}</span>
              <span className="badge">{metric.requiresJudge ? "LLM judge" : "Deterministic"}</span>
            </div>
            <h2>{metric.name}</h2>
            <p>{metric.description}</p>
            <div className="requirements">
              <strong>Case requirements</strong>
              {metric.caseRequirements.map((requirement) => (
                <div key={requirement.caseKind}>
                  <small>{requirement.caseKind.replaceAll("_", " ")}</small>
                  <span>{requirement.requiredFields.join(", ") || "No additional fields"}</span>
                </div>
              ))}
            </div>
          </article>
        ))}
      </div>
      {metrics?.length === 0 && <div className="data-state">No metrics match your search.</div>}
    </>
  );
}
