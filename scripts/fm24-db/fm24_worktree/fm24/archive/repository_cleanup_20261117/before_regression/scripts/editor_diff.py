#!/usr/bin/env python3
"""Semantic diff for two FM24 editor-data XML files."""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from editor_data_common import (  # noqa: E402
    GEN_ROOT,
    editor_records,
    ensure_workspace_path,
    first_direct_value,
    record_identity,
    safe_stem,
    stable_item_key,
    xml_value,
)

MAX_MARKDOWN_CHANGES = 500


def record_file_type(record: ET.Element) -> str:
    return first_direct_value(record, "file_type") or "<no-file-type>"


def _container_signature(element: ET.Element) -> dict[str, Any]:
    return {
        "tag": element.tag,
        "attrs": {key: value for key, value in element.attrib.items()
                  if key not in {"id", "value"}},
    }


def flatten_record(record: ET.Element) -> dict[str, dict[str, Any]]:
    """Flatten XML to stable field paths; list order is preserved for unkeyed items."""
    result: dict[str, dict[str, Any]] = {}

    def visit(element: ET.Element, path: str) -> None:
        if element.tag in {"record", "list"}:
            result[path or "/"] = _container_signature(element)
            counters: Counter[tuple[str, str | None]] = Counter()
            for child in element:
                key = (child.tag, child.get("id"))
                counters[key] += 1
                name = child.get("id") or child.tag
                suffix = f"#{counters[key]}" if counters[key] > 1 else ""
                child_path = f"{path}/{name}{suffix}"
                if element.tag == "list" and child.tag == "record":
                    item_key = stable_item_key(child, counters[key] - 1)
                    child_path = f"{path}/{{{item_key}}}"
                elif element.tag == "list" and child.tag != "record":
                    child_path = f"{path}/[{counters[key] - 1}]/{child.tag}"
                visit(child, child_path)
            return

        result[path] = {
            "tag": element.tag,
            "value": xml_value(element),
            "attrs": {key: value for key, value in element.attrib.items()
                      if key not in {"id", "value"}},
        }

    visit(record, "")
    return result


def records_by_identity(path: Path) -> tuple[dict[str, ET.Element], list[str]]:
    root = ET.parse(path).getroot()
    records = editor_records(root)
    files_list = next((child for child in root
                       if child.tag == "list" and child.get("id") == "files"), None)
    if files_list is not None:
        # Preserve root-level editor metadata (notably db_changes/version),
        # which is outside <list id="files"> but can contain real edits.
        metadata_children = [child for child in root if child is not files_list]
        if metadata_children:
            metadata = ET.Element("record")
            ET.SubElement(metadata, "string", {
                "id": "file_type", "value": "__document_metadata__"
            })
            for child in metadata_children:
                metadata.append(ET.fromstring(ET.tostring(child, encoding="utf-8")))
            records.append(metadata)
    result: dict[str, ET.Element] = {}
    duplicate_notes: list[str] = []
    seen: Counter[str] = Counter()
    for index, record in enumerate(records, start=1):
        identity = record_identity(record, occurrence=index)
        seen[identity] += 1
        if seen[identity] > 1:
            duplicate_notes.append(identity)
            identity = f"{identity}|duplicate#{seen[identity]}"
        result[identity] = record
    return result, duplicate_notes


def diff_files(left_path: str | Path, right_path: str | Path) -> dict[str, Any]:
    left_path, right_path = Path(left_path), Path(right_path)
    left_records, left_duplicates = records_by_identity(left_path)
    right_records, right_duplicates = records_by_identity(right_path)
    left_keys, right_keys = set(left_records), set(right_records)

    added = []
    removed = []
    changed = []
    for identity in sorted(right_keys - left_keys):
        record = right_records[identity]
        added.append({
            "identity": identity,
            "file_type": record_file_type(record),
            "field_count": len(flatten_record(record)),
        })
    for identity in sorted(left_keys - right_keys):
        record = left_records[identity]
        removed.append({
            "identity": identity,
            "file_type": record_file_type(record),
            "field_count": len(flatten_record(record)),
        })

    for identity in sorted(left_keys & right_keys):
        before_fields = flatten_record(left_records[identity])
        after_fields = flatten_record(right_records[identity])
        differences = []
        for path in sorted(before_fields.keys() | after_fields.keys()):
            before = before_fields.get(path)
            after = after_fields.get(path)
            if before != after:
                differences.append({"path": path, "before": before, "after": after})
        if differences:
            changed.append({
                "identity": identity,
                "file_type": record_file_type(left_records[identity]),
                "changes": differences,
            })

    changed_field_count = sum(len(item["changes"]) for item in changed)
    return {
        "tool": "editor_diff.py",
        "left": str(left_path.resolve()),
        "right": str(right_path.resolve()),
        "identity_strategy": "file_type + DBID/uid/large/direct database key; anonymous records use source order",
        "summary": {
            "left_records": len(left_records),
            "right_records": len(right_records),
            "added_records": len(added),
            "removed_records": len(removed),
            "changed_records": len(changed),
            "changed_fields": changed_field_count,
            "duplicate_identities_left": left_duplicates,
            "duplicate_identities_right": right_duplicates,
        },
        "added": added,
        "removed": removed,
        "changed": changed,
    }


def _md_cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", "<br>")


def render_markdown(result: dict[str, Any]) -> str:
    summary = result["summary"]
    lines = [
        "# Editor data semantic diff",
        "",
        f"- Left: `{result['left']}`",
        f"- Right: `{result['right']}`",
        f"- Identity: {result['identity_strategy']}",
        "",
        "## Summary",
        "",
        "| Added records | Removed records | Changed records | Changed fields |",
        "|---:|---:|---:|---:|",
        f"| {summary['added_records']} | {summary['removed_records']} | "
        f"{summary['changed_records']} | {summary['changed_fields']} |",
        "",
    ]
    for section, label in (("added", "Added records"), ("removed", "Removed records")):
        rows = result[section]
        lines.extend([f"## {label}", ""])
        if not rows:
            lines.extend(["None.", ""])
            continue
        lines.extend(["| File type | Identity | Fields |", "|---|---|---:|"])
        for row in rows:
            lines.append(f"| {_md_cell(row['file_type'])} | `{_md_cell(row['identity'])}` | "
                         f"{row['field_count']} |")
        lines.append("")

    lines.extend(["## Changed fields", ""])
    changed_rows = [(record, change) for record in result["changed"]
                    for change in record["changes"]]
    if not changed_rows:
        lines.extend(["None.", ""])
    else:
        lines.extend(["| Record | Path | Before | After |", "|---|---|---|---|"])
        for record, change in changed_rows[:MAX_MARKDOWN_CHANGES]:
            before = json.dumps(change["before"], ensure_ascii=False, separators=(",", ":"))
            after = json.dumps(change["after"], ensure_ascii=False, separators=(",", ":"))
            lines.append(f"| `{_md_cell(record['identity'])}` | `{_md_cell(change['path'])}` | "
                         f"`{_md_cell(before)}` | `{_md_cell(after)}` |")
        if len(changed_rows) > MAX_MARKDOWN_CHANGES:
            lines.extend(["", f"Markdown truncated after {MAX_MARKDOWN_CHANGES} field changes; "
                          "the JSON contains the full diff."])
        lines.append("")
    if summary["duplicate_identities_left"] or summary["duplicate_identities_right"]:
        lines.extend(["## Identity notes", "",
                      "Duplicate identity keys were disambiguated by occurrence order. "
                      "Anonymous records also use source order, so reordering those records "
                      "can appear as edits.", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare editor-data XML by file_type and database identity; emit JSON and Markdown."
    )
    parser.add_argument("left", help="baseline XML")
    parser.add_argument("right", help="modified XML")
    parser.add_argument("--out-dir", default=str(GEN_ROOT / "diffs"),
                        help="workspace directory for default JSON/Markdown outputs")
    parser.add_argument("--json-out", help="workspace JSON output path")
    parser.add_argument("--markdown-out", help="workspace Markdown output path")
    args = parser.parse_args()

    left_path, right_path = Path(args.left), Path(args.right)
    try:
        output_dir = ensure_workspace_path(args.out_dir)
        json_path = ensure_workspace_path(args.json_out) if args.json_out else None
        markdown_path = ensure_workspace_path(args.markdown_out) if args.markdown_out else None
        result = diff_files(left_path, right_path)
    except (OSError, ET.ParseError, ValueError) as exc:
        parser.error(str(exc))

    name = f"{safe_stem(left_path.stem)}_vs_{safe_stem(right_path.stem)}"
    json_path = json_path or output_dir / f"{name}.json"
    markdown_path = markdown_path or output_dir / f"{name}.md"
    json_path = ensure_workspace_path(json_path)
    markdown_path = ensure_workspace_path(markdown_path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    markdown_path.write_text(render_markdown(result), encoding="utf-8")
    summary = result["summary"]
    print(f"{summary['added_records']} added, {summary['removed_records']} removed, "
          f"{summary['changed_records']} changed records / {summary['changed_fields']} fields")
    print(f"JSON: {json_path}\nMarkdown: {markdown_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
