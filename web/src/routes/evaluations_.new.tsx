import { useQueryClient } from "@tanstack/react-query";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { createEvaluation } from "../api/generated/client";
import { EvaluationForm } from "../features/evaluations/evaluation-form";
export const Route = createFileRoute("/evaluations_/new")({ component: NewEvaluation });
function NewEvaluation() {
  const client = useQueryClient();
  const navigate = useNavigate();
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">EVALUATION LIBRARY</span>
          <h1>Create evaluation</h1>
          <p>Define your target and scorecard, then add cases.</p>
        </div>
      </div>
      <EvaluationForm
        onSave={async (request) => {
          const evaluation = await createEvaluation(request);
          await client.invalidateQueries({ queryKey: ["/v1/evaluations"] });
          await navigate({
            to: "/evaluations/$evaluationId",
            params: { evaluationId: evaluation.id },
          });
        }}
      />
    </>
  );
}
