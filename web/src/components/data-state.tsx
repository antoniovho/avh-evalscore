export function DataState({
  pending,
  error,
  retry,
}: {
  pending: boolean;
  error: unknown;
  retry: () => void;
}) {
  if (pending)
    return (
      <div className="data-state" role="status">
        Loading workspace data…
      </div>
    );
  if (error)
    return (
      <div className="data-state" role="alert">
        <strong>We couldn’t load this data.</strong>
        <p>
          {error instanceof Error
            ? error.message
            : "Please check the API connection and try again."}
        </p>
        <button type="button" className="button" onClick={retry}>
          Try again
        </button>
      </div>
    );
  return null;
}
