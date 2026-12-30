import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { useGetPrompt, useGetPromptVersion, useListPromptVersions } from "../api/generated/client";
import { DataState } from "../components/data-state";
import { PromptEditor, VersionDiff } from "../features/prompts/prompt-editor";
export const Route = createFileRoute("/prompts_/$promptId")({ component: PromptDetail });
function PromptDetail() {
  const { promptId } = Route.useParams();
  const prompt = useGetPrompt(promptId);
  const versions = useListPromptVersions(promptId, { limit: 100 });
  const [selected, setSelected] = useState(1);
  const current = useGetPromptVersion(promptId, selected);
  const previous = useGetPromptVersion(promptId, Math.max(1, selected - 1), {
    query: { enabled: selected > 1 },
  });
  if (!prompt.data)
    return (
      <DataState
        pending={prompt.isPending}
        error={prompt.error}
        retry={() => void prompt.refetch()}
      />
    );
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">PROMPT REGISTRY</span>
          <h1>{prompt.data.name}</h1>
          <p>{prompt.data.description}</p>
        </div>
      </div>
      <section className="panel">
        <h2>Versions</h2>
        <select
          aria-label="Prompt version"
          value={selected}
          onChange={(event) => setSelected(Number(event.target.value))}
        >
          {versions.data?.data.map((version) => (
            <option key={version.version} value={version.version}>
              v{version.version} · {version.origin}
            </option>
          ))}
        </select>
      </section>
      <DataState
        pending={current.isPending}
        error={current.error}
        retry={() => void current.refetch()}
      />
      {current.data && selected > 1 && previous.data && (
        <VersionDiff left={previous.data} right={current.data} />
      )}
      <PromptEditor
        initial={prompt.data}
        onSaved={() => {
          void prompt.refetch();
          void versions.refetch();
        }}
      />
    </>
  );
}
