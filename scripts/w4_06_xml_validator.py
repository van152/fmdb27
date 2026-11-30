#!/usr/bin/env python3
"""Validate editor-style FM27 league XML and report FMF field coverage."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import sys

from lxml import etree as ET

import schema_loader

ROOT = Path(__file__).resolve().parents[1]
INTEGER_RANGES = {
    "integer": (-(2**31), 2**31 - 1),
    "unsigned": (0, 2**32 - 1),
    "large": (-(2**63), 2**63 - 1),
    "unsigned_large": (0, 2**64 - 1),
}


def load_schema():
    return schema_loader.load_module("fmf_basic_instance_schema.json")["basic_observed"]


def parse_xml(source: Path | bytes):
    data = source if isinstance(source, bytes) else source.read_bytes()
    parser = ET.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
    return ET.fromstring(data, parser=parser)


def rule_groups(root):
    found = []
    if root.tag == "record" and root.get("id") in {"rule_group", "rule_group_female"}:
        found.append((root, f"/basic/[]/{root.get('id')}"))
    else:
        for key in ("rule_group", "rule_group_female"):
            for element in root.findall(f"record[@id='{key}']"):
                found.append((element, f"/basic/[]/{key}"))
    return found


def scalar_error(element):
    tag = element.tag
    attrs = element.attrib
    if tag in INTEGER_RANGES:
        raw = attrs.get("value")
        try:
            value = int(raw)
        except (TypeError, ValueError):
            return f"{tag} requires an integer value attribute"
        low, high = INTEGER_RANGES[tag]
        if not low <= value <= high:
            return f"{tag} value {value} is outside {low}..{high}"
    elif tag == "boolean":
        if attrs.get("value") not in {"true", "false", "1", "0"}:
            return "boolean value must be true, false, 1, or 0"
    elif tag == "string":
        if "value" not in attrs:
            return "string requires a value attribute"
    elif tag == "date":
        try:
            date(int(attrs["year"]), int(attrs["month"]), int(attrs["day"]))
            int(attrs.get("time", "0"))
        except (KeyError, TypeError, ValueError):
            return "date requires valid year, month, day, and time attributes"
    return None


def validate_rule_group(element, base_path, schema):
    errors = []
    warnings = []
    stats = {"elements": 1, "fields": 0, "lists": 0, "records": 0}

    def walk(parent, path):
        seen = set()
        for child in parent:
            if not isinstance(child.tag, str):
                continue
            key = child.get("id", "[]")
            child_path = f"{path}/{key}"
            allowed = schema.get(path)
            if allowed is None:
                errors.append({"line": child.sourceline, "path": child_path, "message": "parent path is not in the instance schema"})
                continue
            tags = allowed.get(key)
            if tags is None:
                errors.append({"line": child.sourceline, "path": child_path, "message": "unknown field for this parent path"})
                continue
            if child.tag not in tags:
                errors.append({"line": child.sourceline, "path": child_path,
                               "message": f"type {child.tag!r} is not allowed here; expected {', '.join(tags)}"})
                continue
            stats["elements"] += 1
            if child.tag == "list":
                stats["lists"] += 1
            elif child.tag == "record":
                stats["records"] += 1
            else:
                stats["fields"] += 1
                problem = scalar_error(child)
                if problem:
                    errors.append({"line": child.sourceline, "path": child_path, "message": problem})
            if key != "[]":
                if key in seen:
                    warnings.append({"line": child.sourceline, "path": child_path, "message": "duplicate sibling id"})
                seen.add(key)
            if child.tag in {"record", "list"}:
                walk(child, child_path)

    if element.tag != "record" or base_path not in schema:
        errors.append({"line": element.sourceline, "path": base_path, "message": "invalid rule-group root"})
    else:
        walk(element, base_path)
    return errors, warnings, stats


def validate_document(root, schema=None):
    schema = schema or load_schema()
    groups = rule_groups(root)
    result = {"ok": False, "rule_groups": [], "errors": [], "warnings": [], "stats": {"elements": 0, "fields": 0, "lists": 0, "records": 0}}
    if not groups:
        result["errors"].append({"line": root.sourceline, "path": "/", "message": "no rule_group or rule_group_female record found"})
        return result
    validated_ids = {element.get("id") for element, _ in groups}
    result["unvalidated_envelope_fields"] = [child.get("id", "[]") for child in root
                                               if isinstance(child.tag, str) and child.get("id") not in validated_ids]
    for element, base_path in groups:
        errors, warnings, stats = validate_rule_group(element, base_path, schema)
        result["rule_groups"].append({"id": element.get("id"), "path": base_path, "errors": len(errors), "warnings": len(warnings)})
        result["errors"].extend(errors)
        result["warnings"].extend(warnings)
        for key, value in stats.items():
            result["stats"][key] += value
    result["ok"] = not result["errors"]
    return result


def semantic_index():
    return schema_loader.load_module("w5_02_rule_group_dictionary")["field_index"]


def coverage(root, manifest):
    required = manifest.get("required") if isinstance(manifest, dict) else manifest
    if not isinstance(required, list) or not required:
        raise ValueError("manifest must contain a non-empty required list")
    evidence = manifest.get("native_evidence", {}) if isinstance(manifest, dict) else {}
    groups = rule_groups(root)
    if not groups:
        raise ValueError("XML has no rule_group or rule_group_female record")
    actual = Counter()

    def collect(parent, relative):
        for node in parent:
            if not isinstance(node.tag, str):
                continue
            key = node.get("id", "[]")
            path = f"{relative}/{key}" if relative else key
            actual[path] += 1
            if node.tag in {"record", "list"}:
                collect(node, path)

    for element, _base in groups:
        collect(element, "")
    index = semantic_index()
    rows = []
    for item in required:
        path = item.get("path") if isinstance(item, dict) else item
        if not isinstance(path, str) or not path.strip("/"):
            raise ValueError(f"invalid required path: {path!r}")
        path = path.strip("/")
        leaf = next((part for part in reversed(path.split("/")) if part != "[]"), None)
        candidates = index.get(leaf, [])
        present = bool(actual[path])
        native = evidence.get(path) if isinstance(evidence, dict) else None
        rows.append({"path": path, "present": present, "instances": actual[path],
                     "semantic_candidates": len(candidates), "native_evidence": native,
                     "status": "native_recorded" if present and native else "semantic_candidate" if present and candidates
                     else "structure_only" if present else "missing"})
    total = len(rows)
    present = sum(row["present"] for row in rows)
    documented = sum(bool(row["semantic_candidates"]) for row in rows)
    native = sum(bool(row["native_evidence"]) for row in rows)
    return {"workflow": manifest.get("workflow", "unnamed") if isinstance(manifest, dict) else "unnamed",
            "required": total, "present": present, "semantic_candidates": documented, "native_evidence": native,
            "structural_coverage": round(present / total, 4),
            "semantic_candidate_coverage": round(documented / total, 4),
            "native_evidence_coverage": round(native / total, 4), "rows": rows,
            "note": "Semantic candidates come from the rule-group dictionary; native evidence must be supplied per workflow."}


def explain(query):
    dictionary = schema_loader.load_module("w5_02_rule_group_dictionary")
    needle = query.casefold()
    rows = []
    for field in dictionary["fields"]:
        haystack = " ".join([field["property_id"], field["name_en"], field["name_zh"], "/".join(field["full_path"])]).casefold()
        if needle in haystack:
            rows.append({key: field.get(key) for key in
                         ("full_path", "property_id", "name_en", "name_zh", "value_type_normalized", "database_table_type", "is_optional")})
    return {"query": query, "matches": len(rows), "rows": rows[:50]}


def selftest():
    schema = load_schema()
    good = b'<record><record id="rule_group"><integer id="nation" value="1"/><list id="league_comps"><record><integer id="competition" value="2"/><integer id="number_rounds" value="3"/></record></list></record></record>'
    result = validate_document(parse_xml(good), schema)
    if not result["ok"]:
        raise ValueError(f"synthetic valid XML failed: {result['errors']}")
    bad = parse_xml(good.replace(b'<integer id="nation" value="1"/>', b'<string id="nation" value="1"/>'))
    if validate_document(bad, schema)["ok"]:
        raise ValueError("type mismatch was not rejected")
    unknown = parse_xml(good.replace(b'<integer id="nation" value="1"/>', b'<integer id="invented_field" value="1"/>'))
    if validate_document(unknown, schema)["ok"]:
        raise ValueError("unknown field was not rejected")
    report = coverage(parse_xml(good), {"workflow": "synthetic", "required": ["nation", "league_comps/[]/number_rounds", "missing_field"]})
    if report["present"] != 2 or report["semantic_candidates"] != 2:
        raise ValueError("coverage accounting failed")
    print("XML validator selftest OK")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit machine-readable output")
    parser.add_argument("--selftest", action="store_true")
    subs = parser.add_subparsers(dest="command")
    validate = subs.add_parser("validate", help="validate official-style league XML")
    validate.add_argument("input", type=Path)
    validate.add_argument("--json", dest="json_sub", action="store_true")
    explain_parser = subs.add_parser("explain", help="look up rule-field semantics")
    explain_parser.add_argument("query")
    explain_parser.add_argument("--json", dest="json_sub", action="store_true")
    cover = subs.add_parser("coverage", help="measure required-field coverage for an FMF workflow")
    cover.add_argument("input", type=Path)
    cover.add_argument("--manifest", type=Path, required=True)
    cover.add_argument("--json", dest="json_sub", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest == bool(args.command):
        parser.error("choose one subcommand or --selftest")
    try:
        if args.selftest:
            selftest()
            return 0
        if args.command == "validate":
            result = validate_document(parse_xml(args.input))
        elif args.command == "explain":
            result = explain(args.query)
        else:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            result = coverage(parse_xml(args.input), manifest)
        if args.json or getattr(args, "json_sub", False):
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "validate":
            print(f"XML validation: {'PASS' if result['ok'] else 'FAIL'}; fields={result['stats']['fields']}; errors={len(result['errors'])}")
            for issue in result["errors"][:20]:
                print(f"line {issue['line']}: {issue['path']}: {issue['message']}")
        elif args.command == "explain":
            print(f"{result['matches']} semantic matches")
            for row in result["rows"]:
                print(f"{'/'.join(row['full_path'])}: {row['name_en']} ({row['value_type_normalized']})")
        else:
            print(f"{args.manifest}: required={result['required']} present={result['present']} "
                  f"semantic_candidates={result['semantic_candidates']} native_evidence={result['native_evidence']}")
        return 0 if result.get("ok", True) else 1
    except (OSError, ValueError, KeyError, TypeError, ET.LxmlError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
