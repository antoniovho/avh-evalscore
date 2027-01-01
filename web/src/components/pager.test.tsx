import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { Pager } from "./pager";

it.each([
  [0, 0, 10, "0 records · Page 0 of 0"],
  [0, 1, 10, "1 records · Page 1 of 1"],
  [0, 46, 10, "46 records · Page 1 of 5"],
  [40, 46, 10, "46 records · Page 5 of 5"],
  [20, 40, 20, "40 records · Page 2 of 2"],
])("shows page totals for offset %i, total %i and limit %i", (offset, total, limit, text) => {
  render(<Pager offset={offset} total={total} limit={limit} busy={false} onChange={vi.fn()} />);
  expect(screen.getByText(text)).toBeInTheDocument();
});

it("updates the total after filtering and retains navigation", async () => {
  const onChange = vi.fn();
  const { rerender } = render(
    <Pager offset={10} total={46} busy={false} onChange={onChange} itemLabel="evaluations" />,
  );
  expect(screen.getByText("46 evaluations · Page 2 of 5")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Next" }));
  expect(onChange).toHaveBeenLastCalledWith(20);
  await userEvent.click(screen.getByRole("button", { name: "Previous" }));
  expect(onChange).toHaveBeenLastCalledWith(0);
  rerender(<Pager offset={0} total={3} busy={false} onChange={onChange} itemLabel="evaluations" />);
  expect(screen.getByText("3 evaluations · Page 1 of 1")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
});
