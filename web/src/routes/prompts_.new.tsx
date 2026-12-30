import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { PromptEditor } from "../features/prompts/prompt-editor";
export const Route = createFileRoute("/prompts_/new")({ component: NewPrompt });
function NewPrompt() {
  const navigate = useNavigate();
  return (
    <>
      <Link to="/prompts" className="text-link">
        ← All prompts
      </Link>
      <div className="page-heading">
        <h1>Create prompt</h1>
      </div>
      <PromptEditor
        onSaved={(prompt) =>
          void navigate({ to: "/prompts/$promptId", params: { promptId: prompt.id } })
        }
      />
    </>
  );
}
