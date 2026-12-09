#!/usr/bin/env python3
"""Generate or patch FM24 editor-data XML from a compact JSON specification."""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from editor_data_common import (  # noqa: E402
    DEFAULT_SCHEMA,
    GEN_ROOT,
    editor_records,
    ensure_workspace_path,
    first_direct_value,
    record_identity,
    load_schema,
    schema_index,
    xml_value,
)

IdProvider = Callable[[str, dict[str, Any]], str | int]


def generate_id(kind: str, context: dict[str, Any],
                id_provider: IdProvider | None = None) -> str:
    """Explicit ID-generation hook; no undocumented FM ID algorithm is guessed."""
    if id_provider is None:
        raise ValueError(
            f"ID generation requested for {kind!r}, but no ID provider was supplied. "
            "Use an existing object's serialized ID pattern or pass --id-provider."
        )
    return str(id_provider(kind, context))


def load_id_provider(spec: str | None) -> IdProvider | None:
    if not spec:
        return None
    if ":" not in spec:
        raise ValueError("--id-provider must be FILE.py:function or module:function")
    module_spec, function_name = spec.rsplit(":", 1)
    module_path = Path(module_spec).expanduser()
    if module_path.is_file():
        module_name = f"editor_gen_id_provider_{module_path.stem}"
        loader_spec = importlib.util.spec_from_file_location(module_name, module_path)
        if loader_spec is None or loader_spec.loader is None:
            raise ValueError(f"cannot load ID provider from {module_path}")
        module = importlib.util.module_from_spec(loader_spec)
        loader_spec.loader.exec_module(module)
    else:
        module = importlib.import_module(module_spec)
    provider = getattr(module, function_name, None)
    if not callable(provider):
        raise ValueError(f"ID provider {spec!r} is not callable")
    return provider


def _scalar_text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int, float)):
        return str(value)
    raise ValueError(f"unsupported scalar value {value!r}")


def _infer_tag(field_id: str | None, value: Any,
               index: dict[str, Any]) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        definitions = index["by_id"].get(field_id or "", [])
        types = {definition.get("type") for definition in definitions}
        if types & {"database_record_unique_id", "unique_id", "large"}:
            raise ValueError(
                f"field {field_id!r} is ID-shaped in schema; specify an explicit XML node/tag "
                "to avoid guessing its integer/unsigned/large representation"
            )
        if "cash" in types and value >= 0:
            return "unsigned"
        return "integer"
    if isinstance(value, float):
        return "real"
    if isinstance(value, str):
        definitions = index["by_id"].get(field_id or "", [])
        if any(definition.get("type") in {"enum", "multiple_enum", "string"}
               for definition in definitions):
            return "string"
        return "string"
    raise ValueError(f"cannot infer XML scalar type for {value!r}")


def _element_from_tree_spec(spec: dict[str, Any], *, id_provider: IdProvider | None,
                            context: dict[str, Any]) -> ET.Element:
    if not isinstance(spec, dict) or not isinstance(spec.get("tag"), str):
        raise ValueError("XML tree nodes must be objects with a string 'tag'")
    tag = spec["tag"]
    attributes: dict[str, str] = {}
    if spec.get("id") is not None:
        attributes["id"] = str(spec["id"])
    attrs = spec.get("attrs", {})
    if not isinstance(attrs, dict):
        raise ValueError("node 'attrs' must be an object")
    attributes.update({str(key): _scalar_text(value) for key, value in attrs.items()
                       if key not in {"id", "value"}})
    element = ET.Element(tag, attributes)

    if "generate_id" in spec:
        kind_value = spec["generate_id"]
        kind = str(kind_value.get("kind")) if isinstance(kind_value, dict) else str(kind_value)
        generation_context = dict(context)
        generation_context.update({"node_tag": tag, "node_id": spec.get("id")})
        element.set("value", generate_id(kind, generation_context, id_provider))
    elif "value" in spec:
        element.set("value", _scalar_text(spec["value"]))
    if "text" in spec:
        element.text = str(spec["text"])
    children = spec.get("children", [])
    if not isinstance(children, list):
        raise ValueError("node 'children' must be a list")
    for child_spec in children:
        element.append(_element_from_tree_spec(
            child_spec, id_provider=id_provider,
            context={**context, "parent_tag": tag, "parent_id": spec.get("id")},
        ))
    return element


def _node_from_field_value(field_id: str, value: Any,
                           index: dict[str, Any], id_provider: IdProvider | None = None,
                           context: dict[str, Any] | None = None) -> ET.Element:
    context = context or {}
    if isinstance(value, dict) and "tag" in value:
        spec = dict(value)
        spec.setdefault("id", field_id)
        return _element_from_tree_spec(spec, id_provider=id_provider, context=context)
    tag = _infer_tag(field_id, value, index)
    return ET.Element(tag, {"id": field_id, "value": _scalar_text(value)})


def _build_skeleton(spec: dict[str, Any], index: dict[str, Any],
                    id_provider: IdProvider | None) -> ET.Element:
    if isinstance(spec.get("root"), dict):
        root = _element_from_tree_spec(spec["root"], id_provider=id_provider,
                                       context={"mode": "skeleton"})
    elif isinstance(spec.get("records"), list):
        root = ET.Element("record")
        files = ET.SubElement(root, "list", {"id": "files"})
        for record_spec in spec["records"]:
            if not isinstance(record_spec, dict) or "file_type" not in record_spec:
                raise ValueError("each skeleton record requires 'file_type'")
            record = ET.SubElement(files, "record")
            ET.SubElement(record, "string", {
                "id": "file_type", "value": _scalar_text(record_spec["file_type"])
            })
            fields = record_spec.get("fields", {})
            if not isinstance(fields, dict):
                raise ValueError("skeleton record 'fields' must be an object")
            context = {"file_type": str(record_spec["file_type"])}
            for field_id, value in fields.items():
                record.append(_node_from_field_value(str(field_id), value, index,
                                                     id_provider, context))
    else:
        raise ValueError("skeleton spec requires 'root' tree or 'records' shorthand")
    if root.tag != "record":
        raise ValueError("skeleton root must be a <record>")
    return root


def _parse_path(path: str) -> list[tuple[str, int | None]]:
    tokens: list[tuple[str, int | None]] = []
    for raw in path.strip("/").split("/"):
        if not raw:
            continue
        match = re.fullmatch(r"([^\[\]]+)(?:\[(\d+)\])?", raw)
        if not match:
            raise ValueError(f"invalid field path segment {raw!r} in {path!r}")
        tokens.append((match.group(1), int(match.group(2)) if match.group(2) else None))
    if not tokens:
        raise ValueError("field path cannot be empty")
    return tokens


def _matching_children(parent: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in parent
            if child.get("id") == name or (child.get("id") is None and child.tag == name)]


def _select_child(parent: ET.Element, name: str, index: int | None,
                  *, final: bool = False) -> ET.Element | None:
    matches = _matching_children(parent, name)
    if not matches:
        return None
    if len(matches) == 1 and matches[0].tag == "list" and index is not None:
        items = list(matches[0])
        if index >= len(items):
            if final and index == len(items):
                return None
            raise ValueError(f"list {name!r} has {len(items)} item(s), index {index} is out of range")
        return items[index]
    if index is not None:
        if index >= len(matches):
            if final and index == len(matches):
                return None
            raise ValueError(f"field {name!r} has {len(matches)} occurrence(s), index {index} is out of range")
        return matches[index]
    if len(matches) > 1:
        raise ValueError(f"field {name!r} is ambiguous; use an explicit [index]")
    return matches[0]


def _resolve_parent(record: ET.Element,
                    tokens: list[tuple[str, int | None]]) -> tuple[ET.Element, tuple[str, int | None]]:
    parent = record
    for name, item_index in tokens[:-1]:
        selected = _select_child(parent, name, item_index)
        if selected is None:
            raise ValueError(f"path parent {name!r} does not exist")
        parent = selected
    return parent, tokens[-1]


def _replace_or_update(target: ET.Element, spec_value: Any,
                       field_id: str, index: dict[str, Any],
                       id_provider: IdProvider | None,
                       context: dict[str, Any]) -> ET.Element | None:
    if isinstance(spec_value, dict) and spec_value.get("delete") is True:
        return None
    if isinstance(spec_value, dict) and "tag" in spec_value:
        spec = dict(spec_value)
        spec.setdefault("id", field_id)
        replacement = _element_from_tree_spec(spec, id_provider=id_provider, context=context)
        return replacement
    if target.tag in {"record", "list"}:
        raise ValueError(f"setting container field {field_id!r} requires an explicit {'tag/children' if isinstance(spec_value, dict) else 'node spec'}")
    target.set("value", _scalar_text(spec_value))
    return target


def _apply_set(record: ET.Element, path: str, value: Any,
               index: dict[str, Any], id_provider: IdProvider | None,
               context: dict[str, Any]) -> None:
    tokens = _parse_path(path)
    parent, (field_id, occurrence) = _resolve_parent(record, tokens)
    target = _select_child(parent, field_id, occurrence, final=True)
    if target is None:
        if isinstance(value, dict) and value.get("delete") is True:
            return
        if parent.tag != "record":
            raise ValueError(f"cannot create field {field_id!r} under <{parent.tag}>; parent must be a record")
        new_node = _node_from_field_value(field_id, value, index, id_provider, context)
        parent.append(new_node)
        return
    replacement = _replace_or_update(target, value, field_id, index, id_provider, context)
    if replacement is None:
        parent.remove(target)
    elif replacement is not target:
        # Preserve the original sibling position when replacing an existing node.
        original_index = list(parent).index(target)
        parent.remove(target)
        parent.insert(original_index, replacement)


def _match_values(record: ET.Element, field_id: str) -> list[str]:
    return [value for element in record.iter()
            if element.get("id") == field_id
            for value in [xml_value(element)] if value is not None]


def _matches(record: ET.Element, selector: dict[str, Any]) -> bool:
    root_identity = record_identity(record) if "file_type" in selector else ""
    identity_parts = set(root_identity.split("|"))
    for key, expected in selector.items():
        key = str(key)
        expected_text = _scalar_text(expected)
        if key == "file_type":
            values = [first_direct_value(record, "file_type")]
        elif key == "DBID" and root_identity:
            values = [expected_text if f"DBID={expected_text}" in identity_parts else None]
        elif key in {"uid", "unique_id", "duni"} and root_identity:
            values = [expected_text if f"uid={expected_text}" in identity_parts else None]
        elif key in {"competition", "nation"} and root_identity:
            direct = first_direct_value(record, key)
            matches_identity = f"large={expected_text}" in identity_parts
            values = [direct if direct is not None else
                      (expected_text if matches_identity else None)]
        else:
            values = _match_values(record, key)
        if not values or expected_text not in values:
            return False
    return True


def _apply_patch(root: ET.Element, spec: dict[str, Any], index: dict[str, Any],
                 id_provider: IdProvider | None) -> int:
    operations = spec.get("operations", spec.get("records"))
    if not isinstance(operations, list):
        raise ValueError("patch spec requires an 'operations' list")
    records = editor_records(root)
    applied = 0
    for operation_number, operation in enumerate(operations, start=1):
        if not isinstance(operation, dict) or not isinstance(operation.get("match"), dict):
            raise ValueError(f"operation {operation_number} requires a 'match' object")
        matches = [record for record in records if _matches(record, operation["match"])]
        if len(matches) != 1:
            raise ValueError(f"operation {operation_number}: selector matched {len(matches)} records; expected exactly one")
        sets = operation.get("set", {})
        if not isinstance(sets, dict):
            raise ValueError(f"operation {operation_number} 'set' must be an object mapping paths to values")
        context = {"operation": operation_number, "match": operation["match"]}
        for path, value in sets.items():
            _apply_set(matches[0], str(path), value, index, id_provider, context)
            applied += 1
    return applied


def _write_xml(root: ET.Element, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root, space="  ")
    tree = ET.ElementTree(root)
    tree.write(output, encoding="utf-8", xml_declaration=True, short_empty_elements=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Patch an existing editor-data XML or generate a new one from a JSON skeleton."
    )
    parser.add_argument("--base", help="existing XML to copy and patch (read-only)")
    parser.add_argument("--spec", required=True, help="JSON patch/skeleton specification")
    parser.add_argument("--out", required=True, help="generated XML output, inside D:\\tmp\\fm24")
    parser.add_argument("--schema", default=str(DEFAULT_SCHEMA), help="schema master.json path")
    parser.add_argument("--validation-out", help="validation JSON output path (workspace only)")
    parser.add_argument("--id-provider", help="explicit ID hook as FILE.py:function or module:function")
    args = parser.parse_args()

    try:
        spec_path = Path(args.spec).expanduser().resolve()
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        schema_path = Path(args.schema).expanduser().resolve()
        schema = load_schema(schema_path)
        index = schema_index(schema)
        output = ensure_workspace_path(args.out)
        id_provider = load_id_provider(args.id_provider)
        mode = str(spec.get("mode", "patch" if args.base else "skeleton")).lower()
        if mode in {"patch", "incremental"}:
            if not args.base:
                raise ValueError("patch mode requires --base")
            base_path = Path(args.base).expanduser().resolve()
            root = ET.parse(base_path).getroot()
            if root.tag != "record":
                raise ValueError("base XML root is not <record>")
            operations_applied = _apply_patch(root, spec, index, id_provider)
        elif mode in {"skeleton", "new"}:
            if args.base:
                raise ValueError("skeleton mode does not accept --base")
            root = _build_skeleton(spec, index, id_provider)
            operations_applied = len(spec.get("records", []))
        else:
            raise ValueError(f"unsupported spec mode {mode!r}; use patch or skeleton")
        _write_xml(root, output)
    except (OSError, json.JSONDecodeError, ET.ParseError, ValueError, TypeError, AttributeError) as exc:
        parser.error(str(exc))

    validation_path = (ensure_workspace_path(args.validation_out) if args.validation_out
                       else GEN_ROOT / "validation" / f"{output.stem}.generated.json")
    validator = SCRIPT_DIR / "editor_validate.py"
    command = [sys.executable, "-I", str(validator), str(output), "--schema",
               str(schema_path), "--output", str(validation_path)]
    checked = subprocess.run(command, capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
    if checked.returncode and checked.stdout:
        print(checked.stdout.rstrip())
    if checked.stderr:
        print(checked.stderr.rstrip(), file=sys.stderr)
    try:
        validation = json.loads(validation_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: validator report unavailable: {exc}", file=sys.stderr)
        return 2

    summary = validation.get("summary", {})
    print(f"Generated {output} ({operations_applied} operation(s)); "
          f"validation: {summary.get('errors', 0)} error(s), "
          f"{summary.get('warnings', 0)} warning(s).")
    if summary.get("errors", 0) or checked.returncode:
        print("Generated XML did not pass editor_validate.py; inspect the report above.",
              file=sys.stderr)
        return 2
    print(f"Validation JSON: {validation_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
