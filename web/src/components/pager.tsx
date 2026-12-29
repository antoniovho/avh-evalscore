export function Pager({
  offset,
  total,
  busy,
  onChange,
  limit = 10,
}: {
  offset: number;
  total: number;
  busy: boolean;
  onChange: (offset: number) => void;
  limit?: number;
}) {
  return (
    <div className="pagination">
      <span>
        {total} records · Page {Math.floor(offset / limit) + 1}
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
