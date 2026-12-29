import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { DataState } from "./data-state";
import { EvaluationTable } from "./evaluation-table";

it("announces loading and provides a working retry action", async () => {
  const retry = vi.fn();
  const { rerender } = render(<DataState pending error={null} retry={retry} />);
  expect(screen.getByRole("status")).toHaveTextContent("Loading");
  rerender(<DataState pending={false} error={new Error("Unavailable")} retry={retry} />);
  expect(screen.getByRole("alert")).toHaveTextContent("Unavailable");
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(retry).toHaveBeenCalledOnce();
});
it("provides an honest empty state with no fabricated evaluations", () => {
  render(<EvaluationTable evaluations={[]} />);
  expect(screen.getByText("No evaluations yet")).toBeInTheDocument();
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
});
