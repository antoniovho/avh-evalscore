import { json } from "@codemirror/lang-json";
import CodeMirror from "@uiw/react-codemirror";

export default function JsonEditor({
  value,
  onChange,
  label,
  readOnly = false,
}: {
  value: string;
  onChange?: (value: string) => void;
  label: string;
  readOnly?: boolean;
}) {
  return (
    <fieldset className="json-editor" aria-label={label}>
      <legend className="field-label">{label}</legend>
      <CodeMirror
        value={value}
        onChange={onChange}
        extensions={[json()]}
        readOnly={readOnly}
        editable={!readOnly}
        minHeight="130px"
        maxHeight="360px"
        basicSetup={{ lineNumbers: true, foldGutter: true }}
      />
    </fieldset>
  );
}
