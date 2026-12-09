#!/usr/bin/env python3
"""Build an editor-focused translation_id index from local FM24 static data.

The Editor's format XML supplies translation_id/value pairs for UI labels;
Documents/.../languages/*.ltf supplies KEY-<id> base text and STR-<n> localized
values. This utility keeps those sources distinct and never edits source files.
Run with: python -I scripts/modding_translation_index.py
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
DEFAULT_LANG_DIR = Path.home() / "Documents" / "Sports Interactive" / "Football Manager 2024" / "languages"
FORMAT_ROOT = ROOT / "resources_modding" / "comp editor" / "comp editor" / "format"
DATA_ROOT = GAME / "data" / "database" / "db"
OUT = ROOT / "reports" / "editor_presets" / "translation_index.json"

sys.stdout.reconfigure(encoding="utf-8")

KEY_RE = re.compile(r"^KEY-(\d+)(?:-([A-Za-z0-9]+))?:\s*(.*)$")
STR_RE = re.compile(r"^STR-([^:]+):\s*(.*)$")
COMMENT_RE = re.compile(r"\[(?:COMMENT|Comment|comment)[^\]]*\]", re.IGNORECASE)


def split_comment(value: str) -> tuple[str, list[str]]:
    comments = COMMENT_RE.findall(value)
    display = COMMENT_RE.sub("", value).strip()
    return display, comments


def get_translation_refs(format_root: Path) -> dict[str, dict]:
    refs: dict[str, dict] = {}
    if not format_root.is_dir():
        return refs
    for path in sorted(format_root.rglob("*.xml")):
        try:
            for _, elem in ET.iterparse(path, events=("end",)):
                if elem.tag.rsplit("}", 1)[-1] == "translation":
                    translation_id = elem.attrib.get("translation_id")
                    if translation_id and translation_id.isdigit():
                        row = refs.setdefault(translation_id, {
                            "translation_id": translation_id, "resource_values": [],
                            "resource_source_values": [], "resource_occurrences": 0,
                            "resource_sources": [], "resource_ids": [], "types": []})
                        value = elem.attrib.get("value", "")
                        display, comments = split_comment(value)
                        if display and display not in row["resource_values"]:
                            row["resource_values"].append(display)
                        if value not in row["resource_source_values"]:
                            row["resource_source_values"].append(value)
                        row["resource_occurrences"] += 1
                        rel = path.relative_to(ROOT).as_posix()
                        if rel not in row["resource_sources"] and len(row["resource_sources"]) < 12:
                            row["resource_sources"].append(rel)
                        elem_id = elem.attrib.get("id")
                        if elem_id and elem_id not in row["resource_ids"] and len(row["resource_ids"]) < 12:
                            row["resource_ids"].append(elem_id)
                        elem_type = elem.attrib.get("type")
                        if elem_type and elem_type not in row["types"]:
                            row["types"].append(elem_type)
                        if comments and "comments" not in row:
                            row["comments"] = []
                        if comments:
                            for comment in comments:
                                if comment not in row["comments"] and len(row["comments"]) < 8:
                                    row["comments"].append(comment)
                elem.clear()
        except (ET.ParseError, OSError) as exc:
            print(f"[warn] skipped {path}: {exc}", file=sys.stderr)
    return refs


def parse_ltf(path: Path, needed_ids: set[str]) -> tuple[dict[str, list[dict]], dict]:
    selected: dict[str, list[dict]] = collections.defaultdict(list)
    stats = {"path": str(path), "file_size": path.stat().st_size,
             "sha256": None, "language_name": None, "base_strings": None,
             "key_lines": 0, "str_lines": 0, "nonempty_str_lines": 0,
             "matched_key_variants": 0, "selected_editor_comment_keys": 0}
    digest = hashlib.sha256()
    current: dict | None = None
    current_selected = False
    with path.open("rb") as raw_stream:
        for line_no, raw_line in enumerate(raw_stream, 1):
            digest.update(raw_line)
            line = raw_line.decode("utf-8-sig", errors="replace").rstrip("\r\n")
            if line.startswith("LANGNAME:"):
                stats["language_name"] = line.partition(":")[2].strip()
            elif line.startswith("BASESTRINGS:"):
                stats["base_strings"] = line.partition(":")[2].strip()
            match = KEY_RE.match(line)
            if match:
                stats["key_lines"] += 1
                translation_id, variant, source_text = match.groups()
                display, comments = split_comment(source_text)
                editor_comment = any("editor" in comment.lower() for comment in comments)
                current_selected = translation_id in needed_ids or editor_comment
                if current_selected:
                    current = {
                        "key": f"KEY-{translation_id}" + (f"-{variant}" if variant else ""),
                        "translation_id": translation_id,
                        "variant": variant or None,
                        "base_text": display,
                        "key_source_text": source_text,
                        "comments": comments,
                        "strings": [],
                        "line": line_no,
                    }
                    selected[translation_id].append(current)
                    stats["matched_key_variants"] += 1
                    if editor_comment and translation_id not in needed_ids:
                        stats["selected_editor_comment_keys"] += 1
                else:
                    current = None
                continue
            str_match = STR_RE.match(line)
            if str_match:
                stats["str_lines"] += 1
                string_id, value = str_match.groups()
                if value.strip():
                    stats["nonempty_str_lines"] += 1
                if current_selected and current is not None:
                    current["strings"].append({"string_id": string_id, "value": value})
    stats["sha256"] = digest.hexdigest()
    return selected, stats


def collect_editor_data_observations(tree_dir: Path) -> dict:
    per_file = {}
    aggregate = collections.Counter()
    tag_counts = collections.Counter()
    alpha4_values = collections.Counter()
    files = sorted(tree_dir.glob("*.tree.json")) if tree_dir.is_dir() else []

    def walk(node: dict, counts: collections.Counter) -> None:
        tag = node.get("tag")
        tag_counts[tag] += 1
        if tag == "translation":
            counts["translation_elements"] += 1
            if node.get("translation_id"):
                counts["translation_id_attributes"] += 1
        if tag in ("boolean", "string") and node.get("id") in (
                "is_language_field", "is_client_field") and node.get("value") == "true":
            counts[node["id"]] += 1
        if tag == "string":
            value = node.get("value", "")
            if re.fullmatch(r"[A-Za-z]{4}", value):
                alpha4_values[value] += 1
        for child in node.get("children", []):
            walk(child, counts)

    for path in files:
        counts: collections.Counter = collections.Counter()
        try:
            tree = json.loads(path.read_text(encoding="utf-8"))
            walk(tree, counts)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[warn] editor-data tree skipped {path}: {exc}", file=sys.stderr)
            continue
        per_file[path.name] = dict(counts)
        aggregate.update(counts)
    return {
        "tree_json_count": len(files),
        "counts": dict(aggregate),
        "per_file": per_file,
        "tag_counts": dict(tag_counts),
        "four_ascii_letter_string_values": dict(alpha4_values.most_common()),
        "interpretation": (
            "Counts are observations in saved user editor-data trees. Four-letter values "
            "are raw string values (mostly codes/tokens), not proven locale identifiers."
        ),
    }


def collect_schema_language_fields(master_path: Path) -> dict:
    result = []
    counts = collections.Counter()
    if not master_path.is_file():
        return {"source": str(master_path), "count": 0, "fields": []}
    master = json.loads(master_path.read_text(encoding="utf-8"))
    for filename, records in master.get("entities", {}).items():
        for record in records:
            for field in record.get("fields", []):
                lang = field.get("is_language_field") == "true"
                client = field.get("is_client_field") == "true"
                counts["is_language_field"] += int(lang)
                counts["is_client_field"] += int(client)
                if lang:
                    result.append({"entity_file": filename, "entity": record.get("id"),
                                   "field": field.get("field"), "name": field.get("name"),
                                   "type": field.get("type"),
                                   "max_length": field.get("max_length"),
                                   "is_client_field": client})
    return {"source": str(master_path.relative_to(ROOT)), "counts": dict(counts),
            "count": len(result), "fields": result}


def collect_lang_db_files(data_root: Path) -> list[dict]:
    rows = []
    if not data_root.is_dir():
        return rows
    for path in sorted(data_root.glob("*/*/lang*.dat")):
        with path.open("rb") as stream:
            head = stream.read(64)
        rows.append({
            "path": str(path), "size": path.stat().st_size,
            "header_hex": head[:32].hex(" "),
            "outer_tag": head[2:6].decode("ascii", "replace") if len(head) >= 6 else None,
            "embedded_fmf_offset": head.find(bytes.fromhex("02 01 66 6d 66 2e")),
        })
    return rows


def collect_workspace_lang_db_extract() -> dict:
    index_path = ROOT / "reports" / "editor_schema" / "lang_db_entries.json"
    extract_root = ROOT / "extracted" / "lang_db"
    if not index_path.is_file():
        return {"available": False, "reason": "lang_db_entries.json not found"}
    rows = json.loads(index_path.read_text(encoding="utf-8"))
    present = []
    key_markers = str_markers = 0
    nul_bytes = 0
    samples = []
    for row in rows:
        name = PurePosixPath(row["path"]).name
        path = extract_root / name
        if not path.is_file():
            continue
        raw = path.read_bytes()
        present.append({"path": row["path"], "decoded_size": len(raw)})
        key_markers += raw.count(b"KEY-")
        str_markers += raw.count(b"STR-")
        nul_bytes += raw.count(bytes.fromhex("00"))
        if len(samples) < 24:
            strings = [x.decode("ascii", "replace") for x in re.findall(rb"[ -~]{5,}", raw[:1024 * 1024])[:8]]
            samples.append({"path": row["path"], "header_hex": raw[:16].hex(" "),
                            "printable_text_samples": strings})
    return {
        "available": True, "index": str(index_path.relative_to(ROOT)),
        "extract_directory": str(extract_root.relative_to(ROOT)),
        "indexed_member_count": len(rows), "present_member_count": len(present),
        "decoded_total_bytes_present": sum(x["decoded_size"] for x in present),
        "key_marker_occurrences": key_markers, "str_marker_occurrences": str_markers,
        "nul_byte_count": nul_bytes, "samples": samples,
        "interpretation": (
            "The extracted TAD/FMF members are structured binary database tables with readable "
            "record strings; the checked bytes contain no LTF KEY-/STR- labels. This is not a "
            "decoded UI translation_id index, and record/table field grammar remains unresolved."
        ),
    }


def collect_documents_language_files(language_dir: Path) -> list[dict]:
    rows = []
    if language_dir.is_dir():
        for path in sorted(language_dir.iterdir()):
            if path.is_file():
                rows.append({"path": str(path), "size": path.stat().st_size,
                             "suffix": path.suffix.lower()})
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language-dir", type=Path, default=DEFAULT_LANG_DIR)
    parser.add_argument("--format-root", type=Path, default=FORMAT_ROOT)
    parser.add_argument("--data-root", type=Path, default=DATA_ROOT)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    out = args.out.resolve()
    args.out = out  # QA: relative --out crashed later uses; keep everything absolute
    if not out.is_relative_to(ROOT.resolve()):
        raise SystemExit("--out must be inside this workspace")

    refs = get_translation_refs(args.format_root)
    needed_ids = set(refs)
    exe_report = ROOT / "reports" / "editor_schema" / "EXE_ENUMS.md"
    explicit_ids = set()
    if exe_report.is_file():
        text = exe_report.read_text(encoding="utf-8", errors="replace")
        explicit_ids.update(re.findall(
            r"(?:\btranslation(?:\s+id)?|翻译)\s*[:#]?\s*(\d{5,})\b",
            text, re.IGNORECASE))
    needed_ids.update(explicit_ids)

    language_files = collect_documents_language_files(args.language_dir)
    ltf_stats = {"file_count": 0, "files": [], "available": False}
    ltf_records: dict[str, list[dict]] = collections.defaultdict(list)
    ltf_paths = sorted(args.language_dir.glob("*.ltf")) if args.language_dir.is_dir() else []
    ltf_stats["file_count"] = len(ltf_paths)
    ltf_stats["available"] = bool(ltf_paths)
    for ltf_path in ltf_paths:
        parsed, stats = parse_ltf(ltf_path, needed_ids)
        for translation_id, records in parsed.items():
            for record in records:
                copied = dict(record)
                copied["source_file"] = str(ltf_path)
                ltf_records[translation_id].append(copied)
        ltf_stats["files"].append(stats)

    for translation_id in ltf_records:
        refs.setdefault(translation_id, {
            "translation_id": translation_id, "resource_values": [],
            "resource_source_values": [], "resource_occurrences": 0,
            "resource_sources": [], "resource_ids": [], "types": [],
            "source_kind": "LTF key with editor comment"})

    for translation_id in explicit_ids:
        refs.setdefault(translation_id, {
            "translation_id": translation_id, "resource_values": [],
            "resource_source_values": [], "resource_occurrences": 0,
            "resource_sources": [], "resource_ids": [], "types": [],
            "explicit_reference": "reports/editor_schema/EXE_ENUMS.md"})

    for translation_id, row in refs.items():
        variants = ltf_records.get(translation_id, [])
        row["ltf_key_variants"] = variants
        row["ltf_key_found"] = bool(variants)
        row["base_text"] = row["resource_values"][0] if row.get("resource_values") else (
            variants[0]["base_text"] if variants else None)
        row["ltf_key_texts"] = list(dict.fromkeys(v["base_text"] for v in variants))
        row["resource_ltf_text_mismatch"] = bool(
            row.get("resource_values") and row["ltf_key_texts"] and
            any(text not in row["resource_values"] for text in row["ltf_key_texts"]))
        row["nonempty_ltf_strings"] = sum(
            bool(item["value"].strip()) for variant in variants for item in variant.get("strings", []))

    entries = {key: refs[key] for key in sorted(refs, key=lambda x: int(x))}
    per_ltf_keys = sum(x["key_lines"] for x in ltf_stats["files"])
    per_ltf_strings = sum(x["str_lines"] for x in ltf_stats["files"])
    nonempty_ltf_strings = sum(x["nonempty_str_lines"] for x in ltf_stats["files"])
    output = {
        "format": "FM24 editor translation index (editor-focused, JSON)",
        "generated_by": "scripts/modding_translation_index.py",
        "sources": {
            "editor_format_xml": str(args.format_root),
            "documents_languages_directory": str(args.language_dir),
            "editor_data_tree_json": "reports/editor_data/*.tree.json",
            "schema": "reports/editor_schema/master.json",
            "game_language_database": str(args.data_root),
        },
        "summary": {
            "translation_id_count": len(entries),
            "editor_format_translation_occurrences": sum(
                row.get("resource_occurrences", 0) for row in entries.values()),
            "ids_with_nonempty_resource_value": sum(bool(row.get("resource_values")) for row in entries.values()),
            "ids_with_ltf_key": sum(bool(row.get("ltf_key_found")) for row in entries.values()),
            "ids_with_nonempty_ltf_string": sum(bool(row.get("nonempty_ltf_strings")) for row in entries.values()),
            "resource_ltf_text_mismatch_count": sum(
                bool(row.get("resource_ltf_text_mismatch")) for row in entries.values()),
            "resource_ltf_text_mismatch_examples": [
                {"translation_id": key, "resource_values": row.get("resource_values"),
                 "ltf_key_texts": row.get("ltf_key_texts")}
                for key, row in entries.items() if row.get("resource_ltf_text_mismatch")][:50],
            "explicit_exe_enum_translation_ids": sorted(explicit_ids, key=int),
            "ltf_key_lines": per_ltf_keys,
            "ltf_str_lines": per_ltf_strings,
            "ltf_nonempty_str_lines": nonempty_ltf_strings,
        },
        "provenance_notes": [
            "Editor format XML <translation translation_id=... value=...> entries label editor/schema UI fields; they are not saved database record-name values.",
            "LTF KEY-<id> text is the source/base string; STR-<n> is the localized value. Blank STR values are preserved as blank and are not treated as a translation.",
            "The Documents language directory's example.ltf is a generated Example Language template. Its KEY text is useful base text, but blank STR-1 entries do not provide a translated language pack.",
            "Game lang_db.dat/lang_update_db.dat are TAD wrappers containing an FMF-style database; this index records their headers but does not claim their packed table payloads are UI translation_id maps.",
        ],
        "local_language_files": language_files,
        "ltf": ltf_stats,
        "editor_data_observations": collect_editor_data_observations(ROOT / "reports" / "editor_data"),
        "schema_language_fields": collect_schema_language_fields(ROOT / "reports" / "editor_schema" / "master.json"),
        "game_language_db_files": collect_lang_db_files(args.data_root),
        "workspace_game_lang_db_extract": collect_workspace_lang_db_extract(),
        "entries": entries,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(entries)} translation_ids; {output['summary']['ids_with_ltf_key']} LTF-key matches; "
          f"{output['summary']['editor_format_translation_occurrences']} editor format occurrences; "
          f"output={args.out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
