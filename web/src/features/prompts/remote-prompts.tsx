import { useState } from "react";
import {
  useGetTargetProfilePrompt,
  useListTargetProfilePrompts,
  useListTargetProfiles,
} from "../../api/generated/client";
import { DataState } from "../../components/data-state";

export function RemotePrompts() {
  const profiles = useListTargetProfiles({ kind: "LITELLM" });
  const [profile, setProfile] = useState("");
  return (
    <section className="panel editor-form">
      <h2>LiteLLM prompts · read only</h2>
      <DataState
        pending={profiles.isPending}
        error={profiles.error}
        retry={() => void profiles.refetch()}
      />
      <label>
        Target profile
        <select value={profile} onChange={(event) => setProfile(event.target.value)}>
          <option value="">Select profile</option>
          {profiles.data?.data.map((item) => (
            <option key={item.name} value={item.name}>
              {item.name}
            </option>
          ))}
        </select>
      </label>
      {profile && <RemoteProfile key={profile} profile={profile} />}
    </section>
  );
}
function RemoteProfile({ profile }: { profile: string }) {
  const query = useListTargetProfilePrompts("LITELLM", profile);
  const [selected, setSelected] = useState("");
  const detail = useGetTargetProfilePrompt("LITELLM", profile, selected, {
    query: { enabled: !!selected },
  });
  return (
    <>
      <DataState pending={query.isPending} error={query.error} retry={() => void query.refetch()} />
      {query.data && (
        <>
          <p>
            {query.data.status} {query.data.detail}
          </p>
          <label>
            Remote prompt
            <select value={selected} onChange={(event) => setSelected(event.target.value)}>
              <option value="">Select prompt</option>
              {query.data.prompts.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.id} · v{item.version ?? "unknown"}
                </option>
              ))}
            </select>
          </label>
          {!query.data.prompts.length && <p>No remote prompts available.</p>}
        </>
      )}
      {selected && (
        <DataState
          pending={detail.isPending}
          error={detail.error}
          retry={() => void detail.refetch()}
        />
      )}
      {detail.data && (
        <>
          <h3>
            {detail.data.id} · v{detail.data.version}
          </h3>
          <p>
            {detail.data.promptType} · {detail.data.environments?.join(", ")}
          </p>
          <pre>{detail.data.template ?? "The provider does not expose this template."}</pre>
        </>
      )}
    </>
  );
}
