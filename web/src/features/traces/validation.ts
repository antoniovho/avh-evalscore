import type { ImportTracesRequest, ScheduleTraceRunRequest } from "../../api/generated/models";
import { ImportTracesBody, ScheduleTraceRunBody } from "../../api/generated/schemas";

export function parseTraceImport(text: string): ImportTracesRequest {
  if (new TextEncoder().encode(text).length > 5 * 1024 * 1024)
    throw new Error("Trace import exceeds 5 MiB.");
  return ImportTracesBody.parse(JSON.parse(text));
}
export function traceRunRequest(
  bindings: ScheduleTraceRunRequest["bindings"],
): ScheduleTraceRunRequest {
  const request = ScheduleTraceRunBody.parse({ bindings });
  if (new Set(bindings.map((item) => item.caseId)).size !== bindings.length)
    throw new Error("Each case can be bound only once.");
  return request;
}
