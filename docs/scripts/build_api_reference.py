"""Render and validate the API manual against the pinned OpenAPI contract.

Run from the repository root with code/.venv/bin/python. No network or API writes.
"""

import argparse
import json
from pathlib import Path

import yaml
from openapi_schema_validator import OAS30Validator

ROOT = Path(__file__).resolve().parents[2]
SPEC = yaml.safe_load((ROOT / "web/contracts/openapi.yml").read_text())
EXAMPLES = json.loads((ROOT / "docs/api/examples.json").read_text())
NOTES = json.loads((ROOT / "docs/api/operation-notes.json").read_text())
METHODS = {"get", "post", "patch", "put", "delete"}
GROUPS = {
    "Evaluations": ("evaluations", "Evaluaciones y casos"),
    "Evaluation Runs": ("runs", "Ejecuciones y resultados"),
    "Comparisons": ("comparisons", "Baselines, políticas y comparaciones"),
    "Experiments": ("experiments", "Experimentos"),
    "Prompts": ("prompts", "Prompts y versiones"),
    "Catalog": ("catalog", "Catálogos de métricas y proveedores"),
    "Health": ("health", "Salud del servicio"),
    "Reliability": ("reliability", "Fiabilidad, anotaciones y calibración"),
    "Prompt Optimizations": ("optimizations", "Optimización de prompts"),
    "Imported Traces": ("traces", "Trazas importadas"),
}


def resolve(value):
    while "$ref" in value:
        value = SPEC["components"][value["$ref"].split("/")[2]][value["$ref"].split("/")[-1]]
    return value


def clean(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def type_text(schema):
    if "$ref" in schema:
        name = schema["$ref"].split("/")[-1]
        return f"[{name}](schemas.md#{name.lower()})"
    if "oneOf" in schema or "anyOf" in schema:
        return " / ".join(type_text(s) for s in schema.get("oneOf", schema.get("anyOf", [])))
    if "allOf" in schema:
        return " + ".join(type_text(s) for s in schema["allOf"])
    if schema.get("type") == "array":
        return f"array de {type_text(schema['items'])}"
    return schema.get("type", "JSON") + (f" ({schema['format']})" if "format" in schema else "")


def constraints(schema):
    schema = resolve(schema)
    parts = []
    for key in [
        "enum",
        "default",
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "minLength",
        "maxLength",
        "minItems",
        "maxItems",
        "uniqueItems",
        "pattern",
    ]:
        if key in schema:
            parts.append(f"{key}: `{clean(json.dumps(schema[key], ensure_ascii=False))}`")
    if schema.get("nullable"):
        parts.append("admite null")
    return "; ".join(parts)


def fields(schema):
    schema = resolve(schema)
    if "properties" not in schema:
        return f"Tipo: {type_text(schema)}. {constraints(schema)}\n"
    lines = ["| Campo | Obligatorio | Tipo | Significado y límites |", "| --- | --- | --- | --- |"]
    for name, field in schema["properties"].items():
        description = resolve(field).get("description", "")
        lines.append(
            f"| `{name}` | {'Sí' if name in schema.get('required', []) else 'No'} | "
            f"{type_text(field)} | {clean(description)} {constraints(field)} |"
        )
    if schema.get("additionalProperties") is False:
        lines.append("\nNo admite campos adicionales.")
    return "\n".join(lines) + "\n"


def validate(schema, example, label):
    validator = OAS30Validator({**schema, "components": SPEC["components"]})
    errors = list(validator.iter_errors(example))
    if errors:
        raise ValueError(f"{label}: " + "; ".join(f"{list(e.path)}: {e.message}" for e in errors))


def render_operation(path, method, operation):
    oid = operation["operationId"]
    sample = EXAMPLES[oid]
    lines = [
        f"## {oid}",
        "",
        f"**{method.upper()} `{path}`** — {operation['summary']}",
        "",
        NOTES[oid],
        "",
        "**Detalle del contrato:** " + operation.get("description", ""),
        "",
        "### Entrada",
        "",
    ]
    parameters = [
        resolve(p)
        for p in SPEC["paths"][path].get("parameters", []) + operation.get("parameters", [])
    ]
    if parameters:
        lines += [
            "| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |",
            "| --- | --- | --- | --- | --- |",
        ]
        for p in parameters:
            lines.append(
                f"| `{p['name']}` | {p['in']} | {'Sí' if p.get('required') else 'No'} | "
                f"{type_text(p['schema'])} | {clean(p.get('description', ''))} "
                f"{constraints(p['schema'])} |"
            )
            if p["name"] in sample.get("parameters", {}):
                validate(
                    p["schema"], sample["parameters"][p["name"]], f"{oid} parameter {p['name']}"
                )
        lines.append("")
    else:
        lines += ["Sin parámetros de ruta ni de consulta.", ""]
    request = resolve(operation.get("requestBody", {}))
    content = request.get("content", {})
    if content:
        mime, media = next(iter(content.items()))
        lines += [
            f"Cuerpo {'obligatorio' if request.get('required') else 'opcional'}: `{mime}`. "
            f"Modelo: {type_text(media['schema'])}.",
            "",
            fields(media["schema"]),
            "",
        ]
        if mime == "application/json":
            validate(media["schema"], sample["request"], oid + " request")
        else:
            for record in sample["request"].splitlines():
                validate(
                    {"$ref": "#/components/schemas/CreateEvaluationCaseRequest"},
                    json.loads(record),
                    oid,
                )
    else:
        lines += ["Sin cuerpo de petición.", ""]
    status, response = next(
        (k, resolve(v)) for k, v in operation["responses"].items() if k.startswith("2")
    )
    lines += ["### Salida", "", f"HTTP **{status}** — {response['description']}", ""]
    response_content = response.get("content", {})
    if response_content:
        mime_out, media_out = next(iter(response_content.items()))
        lines += [
            f"`{mime_out}` · {type_text(media_out['schema'])}",
            "",
            fields(media_out["schema"]),
            "",
        ]
        if mime_out == "application/json":
            validate(media_out["schema"], sample["response"], oid + " response")
    else:
        lines += ["Sin cuerpo. No intentes deserializar JSON tras un 204.", ""]
    for name, header in response.get("headers", {}).items():
        lines += [f"Cabecera `{name}`: {header.get('description', 'URI del recurso creado.')}", ""]
    errors = ", ".join(k for k in operation["responses"] if not k.startswith("2"))
    lines += [
        f"Errores declarados: {errors or 'ninguno'}. Véase [errores comunes](README.md#errores).",
        "",
        "### Ejemplo completo",
        "",
        "```bash",
    ]
    url = path.format(**sample.get("parameters", {}))
    query = sample.get("query", {})
    if query:
        from urllib.parse import urlencode

        url += "?" + urlencode(query)
    command = f'curl --fail-with-body -sS -X {method.upper()} "$API_URL{url}"'
    if not path.startswith("/health/"):
        command += ' \\\n  -H "Authorization: Bearer $TOKEN"'
    if content:
        command += f" \\\n  -H 'Content-Type: {mime}' --data-binary @- <<'JSON'\n"
        command += (
            json.dumps(sample["request"], ensure_ascii=False, indent=2)
            if mime == "application/json"
            else sample["request"].rstrip("\n")
        )
        command += "\nJSON"
    lines += [command, "```", "", f"Respuesta ilustrativa HTTP {status}:", ""]
    if response_content:
        text = (
            json.dumps(sample["response"], ensure_ascii=False, indent=2)
            if mime_out == "application/json"
            else sample["response"].rstrip("\n")
        )
        lines += ["```" + ("json" if mime_out == "application/json" else "text"), text, "```", ""]
    else:
        lines += ["```http", f"HTTP/1.1 {status} No Content", "```", ""]
    return "\n".join(lines)


def build():
    pages = {}
    count = 0
    ids = set()
    for path, methods in SPEC["paths"].items():
        for method, operation in methods.items():
            if method not in METHODS:
                continue
            ids.add(operation["operationId"])
            group = operation["tags"][0]
            pages.setdefault(group, []).append((path, method, operation))
            count += 1
    assert ids == set(EXAMPLES) == set(NOTES), "Missing or obsolete operation examples/notes"
    output = {}
    index = [
        "# Índice de endpoints",
        "",
        "Contrato OpenAPI 0.9.0. Generado y validado desde el bundle fijado.",
        "",
        "[Convenciones, autenticación y errores](README.md) · [Modelos y campos](schemas.md)",
        "",
    ]
    for group, operations in pages.items():
        filename, title = GROUPS[group]
        index += [f"## {title}", "", "| Método y ruta | Operación |", "| --- | --- |"]
        heading = [
            f"# {title}",
            "",
            "[Índice](index.md) · [Convenciones y preparación](README.md)",
            "",
            "Los IDs son ilustrativos: sustitúyelos por recursos de tu instalación.",
            "Los ejemplos son independientes; para una secuencia ejecutable usa",
            "[el recorrido completo](../backend-walkthrough.md). Las descripciones se conservan",
            "en su idioma original. Los campos anidados enlazan con su definición completa.",
            "",
        ]
        for path, method, operation in operations:
            oid = operation["operationId"]
            index.append(f"| `{method.upper()} {path}` | [{oid}]({filename}.md#{oid.lower()}) |")
            heading.append(render_operation(path, method, operation))
        output[filename + ".md"] = "\n".join(heading)
        index.append("")
    output["index.md"] = "\n".join(index)
    models = [
        "# Modelos y campos",
        "",
        "[Índice de endpoints](index.md)",
        "",
        "Obligatorio se refiere a presencia, no a ausencia de null. Un campo opcional",
        "puede omitirse; null solo se permite si se indica.",
        "oneOf exige una variante; los discriminadores seleccionan",
        "el tipo concreto. Las descripciones y límites siguientes proceden del contrato fijado.",
        "",
    ]
    for name, schema in SPEC["components"]["schemas"].items():
        models += [f"## {name}", "", schema.get("description", ""), "", fields(schema), ""]
        if "discriminator" in schema:
            models += ["Discriminador: `" + schema["discriminator"]["propertyName"] + "`.", ""]
        if "additionalProperties" in schema and isinstance(schema["additionalProperties"], dict):
            models += ["Valores del mapa: " + type_text(schema["additionalProperties"]), ""]
    output["schemas.md"] = "\n".join(models)
    return output, count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Validate examples and detect documentation drift"
    )
    args = parser.parse_args()
    outputs, total = build()
    for filename, text in outputs.items():
        destination = ROOT / "docs/api" / filename
        if args.check:
            assert destination.exists() and destination.read_text() == text, (
                f"Regenerate {destination}"
            )
        else:
            destination.write_text(text)
    print(f"Validated {total} operations and {len(SPEC['components']['schemas'])} models.")
