import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { useGetPrompt, useGetPromptVersion, useListPromptVersions } from "../api/generated/client";
import { DataState } from "../components/data-state";
import { Pager } from "../components/pager";
import { PromptEditor, VersionDiff } from "../features/prompts/prompt-editor";
export const Route = createFileRoute("/prompts_/$promptId")({ component: PromptDetail });
function PromptDetail() {
  const { promptId } = Route.useParams();
  return <PromptDetailContent key={promptId} promptId={promptId} />;
}
function PromptDetailContent({ promptId }: { promptId: string }) {
  const prompt = useGetPrompt(promptId);
  const [offset, setOffset] = useState(0);
  const versions = useListPromptVersions(promptId, { offset, limit: 10 });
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
      <section className="panel editor-form">
        <h2>Versions</h2>
        <DataState
          pending={versions.isPending}
          error={versions.error}
          retry={() => void versions.refetch()}
        />
        <div>
          {versions.data?.data.map((version) => (
            <button
              type="button"
              className="button"
              key={version.version}
              aria-pressed={selected === version.version}
              onClick={() => setSelected(version.version)}
            >
              v{version.version} · {version.origin}
            </button>
          ))}
        </div>
        {versions.data && (
          <Pager
            offset={offset}
            total={versions.data.pagination.total}
            busy={versions.isFetching}
            onChange={setOffset}
          />
        )}
      </section>
      <DataState
        pending={current.isPending}
        error={current.error}
        retry={() => void current.refetch()}
      />
      {current.data && (
        <section className="panel editor-form">
          <h2>Version {current.data.version}</h2>
          <p className="prompt-provenance">
            {current.data.origin} · {current.data.notes} · {current.data.contentSha256}
          </p>
          {current.data.messages.map((message, index) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: Read-only messages belong to an immutable version and contain no local state.
            <div key={`message-${index}`}>
              <h3>{message.role}</h3>
              <pre>{message.content}</pre>
            </div>
          ))}
        </section>
      )}
      {selected > 1 && (
        <DataState
          pending={previous.isPending}
          error={previous.error}
          retry={() => void previous.refetch()}
        />
      )}
      {current.data && selected > 1 && previous.data && (
        <VersionDiff left={previous.data} right={current.data} />
      )}
      {current.data && (
        <PromptEditor
          key={`${promptId}-${selected}`}
          initial={prompt.data}
          version={current.data}
          onSaved={(saved) => {
            setSelected(saved.latestVersion);
            void prompt.refetch();
            void versions.refetch();
          }}
        />
      )}
    </>
  );
}
