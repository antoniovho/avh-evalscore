import { createRootRoute, Link } from "@tanstack/react-router";
import { Shell } from "../components/shell";

export const Route = createRootRoute({
  component: Shell,
  notFoundComponent: () => (
    <div className="data-state">
      <h1>Page not found</h1>
      <Link to="/">Back to overview</Link>
    </div>
  ),
  errorComponent: ({ reset }) => (
    <div className="data-state" role="alert">
      <h1>Something went wrong</h1>
      <button type="button" className="button" onClick={reset}>
        Try again
      </button>
    </div>
  ),
});
