export function Pager({
  offset,
  total,
  busy,
  onChange,
  limit = 10,
  itemLabel = "records",
}: {
  offset: number;
  total: number;
  busy: boolean;
  onChange: (offset: number) => void;
  limit?: number;
  itemLabel?: string;
}) {
  return (
    <div className="pagination">
      <span>
        {total} {itemLabel} · Page {total === 0 ? 0 : Math.floor(offset / limit) + 1} of{" "}
        {Math.ceil(total / limit)}
      </span>
      <div>
        <button
          type="button"
          className="button"
          disabled={!offset || busy}
          onClick={() => onChange(Math.max(0, offset - limit))}
        >
          Previous
        </button>
        <button
          type="button"
          className="button"
          disabled={offset + limit >= total || busy}
          onClick={() => onChange(offset + limit)}
        >
          Next
        </button>
      </div>
    </div>
  );
}
