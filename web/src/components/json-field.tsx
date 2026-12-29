import { lazy, Suspense } from "react";

const JsonEditor = lazy(() => import("./json-editor"));
export function JsonField(props: {
  value: string;
  onChange?: (value: string) => void;
  label: string;
  readOnly?: boolean;
}) {
  return (
    <Suspense fallback={<p role="status">Loading editor…</p>}>
      <JsonEditor {...props} />
    </Suspense>
  );
}
