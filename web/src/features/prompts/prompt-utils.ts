import type { PromptMessage } from "../../api/generated/models";
export function diffMessages(left: PromptMessage[], right: PromptMessage[]) {
  const max = Math.max(left.length, right.length);
  return Array.from({ length: max }, (_, index) => ({
    index: index + 1,
    left: left[index]?.content ?? "(missing)",
    right: right[index]?.content ?? "(missing)",
    changed:
      left[index]?.role !== right[index]?.role || left[index]?.content !== right[index]?.content,
  }));
}
export function variables(messages: PromptMessage[]) {
  const found: string[] = [];
  for (const message of messages)
    for (const match of message.content.matchAll(/{{\s*([A-Za-z_][A-Za-z0-9_]*)\s*}}/g))
      if (!found.includes(match[1])) found.push(match[1]);
  return found;
}
