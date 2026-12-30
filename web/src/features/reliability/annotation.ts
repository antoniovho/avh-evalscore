import type { AnnotationRequest } from "../../api/generated/models";

export function annotationRequest(
  label: string,
  scoreText: string,
  comment: string,
): AnnotationRequest {
  const score = scoreText.trim() ? Number(scoreText) : null;
  if (score !== null && (!Number.isFinite(score) || score < 0 || score > 1))
    throw new Error("Human score must be between 0 and 1.");
  const passed = label === "pass" ? true : label === "fail" ? false : null;
  if (passed === null && score === null) throw new Error("Choose a human label or enter a score.");
  if (comment.length > 4000) throw new Error("Comment cannot exceed 4000 characters.");
  return { passed, score, comment: comment || null };
}
