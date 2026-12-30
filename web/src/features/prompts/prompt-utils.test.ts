import { describe, expect, it } from "vitest";
import { diffMessages, variables } from "./prompt-utils";

describe("prompt utilities", () => {
  it("extracts variables in first-seen order and marks changed messages", () => {
    const oldMessages = [{ role: "system" as const, content: "Hi {{name}}" }];
    const newMessages = [{ role: "system" as const, content: "Hi {{name}}, {{account}}" }];
    expect(variables(newMessages)).toEqual(["name", "account"]);
    expect(diffMessages(oldMessages, newMessages)[0].changed).toBe(true);
  });
  it("shows added and removed messages explicitly", () => {
    const rows = diffMessages([{ role: "user" as const, content: "one" }], []);
    expect(rows[0].right).toBe("(missing)");
    expect(rows[0].changed).toBe(true);
  });
});
