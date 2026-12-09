#!/usr/bin/env python3
"""Extract the L3 rule-group field-code/runtime lookup crosswalk for b52.

The tool joins three static sources: Hex-Rays metadata registration calls,
PE-backed field-name strings, and the ranking-rule evaluator's immediate code
lookups. The resulting offsets describe a dynamic 16-byte key/value entry, not
fixed offsets in an rlvi C++ object.

Examples:
  py -V:3.12 -I scripts/b52_rule_group_field_metadata.py --help
  py -V:3.12 -I scripts/b52_rule_group_field_metadata.py --selftest
  py -V:3.12 -I scripts/b52_rule_group_field_metadata.py --json
  py -V:3.12 -I scripts/b52_rule_group_field_metadata.py --dump count_teams_from_stage_1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import pefile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PE = ROOT / "input" / "editor.exe"
DEFAULT_INITIALIZER_IDA = ROOT / "reports" / "editor_gen" / "b52_evidence" / "rule_group_meta_builder_impls_ida.json"
DEFAULT_REGISTRY_IDA = ROOT / "reports" / "editor_gen" / "b52_evidence" / "rule_group_meta_builder_ida.json"
DEFAULT_LOOKUP_IDA = ROOT / "reports" / "editor_gen" / "b52_evidence" / "rule_group_field_lookup_ida.json"
DEFAULT_ENGINE_DECOMP = ROOT / "reports" / "editor_gen" / "b52_evidence" / "engine_decomp_14093d3e0.c"
DEFAULT_SCHEMA = ROOT / "reports" / "editor_schema" / "rule_groups.json"
DEFAULT_JSON = ROOT / "reports" / "editor_gen" / "b52_evidence" / "rule_group_field_metadata.json"
EXPECTED_PE_SHA256 = "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"
REGISTRY_FUNCTION = "0x140f968a0"
REGISTRATION_HELPER = "0x14080d1a0"
LOOKUP_THUNK = "0x14093ed60"
LOOKUP_BODY = "0x143886870"
RULE_EVALUATOR = "0x14093d3e0"
CALL_RE = re.compile(
    r"sub_14080D1A0\(([^,]+),\s*(0x[0-9a-fA-F]+)LL,\s*(\d+),\s*0\);"
)

RULE_MEMBERS: dict[str, tuple[str, ...]] = {
    "REQ-TEAMS-RANKING": (
        "level", "top_level", "bottom_level", "number_teams",
        "count_teams_from_stage_1", "count_teams_from_stage_2",
        "count_teams_from_stage_3", "count_teams_from_stage_4",
        "count_teams_from_stage_5", "count_teams_from_stage_6", "requirements",
    ),
    "REQ-RANKING-STAGE-RESOLVE": (
        "level", "type", "competition", "main_stage_name", "sub_stage_name",
        "requirements",
    ),
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _safe_input(raw: str | None, default: Path) -> Path:
    """Keep input paths lexically inside the worktree without following read-only junctions."""
    path = Path(raw) if raw else default
    if not path.is_absolute():
        path = ROOT / path
    path = Path(os.path.abspath(path))
    if not path.is_relative_to(ROOT):
        raise ValueError(f"input must be named inside worktree: {path}")
    return path


def _safe_output(raw: str | None, default: Path) -> Path:
    path = Path(raw) if raw else default
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError(f"output must stay inside worktree: {path}")
    return path


def _pe_string(pe: pefile.PE, raw: bytes, va: int) -> str:
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    offset = pe.get_offset_from_rva(rva)
    end = raw.find(b"\0", offset, min(len(raw), offset + 2048))
    if end < 0:
        raise ValueError(f"unterminated field-name string at {va:#x}")
    return raw[offset:end].decode("ascii")


def _find_record(data: dict[str, Any], target: str) -> dict[str, Any]:
    wanted = target.lower()
    rows = [row for row in data.get("records", []) if str(row.get("target_va", "")).lower() == wanted]
    if not rows:
        raise ValueError(f"missing IDA target record: {target}")
    row = rows[0]
    if row.get("hexrays_status") != "decompiled" or not row.get("decompilation"):
        raise ValueError(f"IDA target is not decompiled: {target}")
    return row


def _schema_fields(schema: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    roots: list[dict[str, Any]] = []
    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if value.get("id") == "rlvi":
                roots.append(value)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
    walk(schema)
    if len(roots) != 1:
        raise ValueError(f"expected one rlvi schema root, got {len(roots)}")
    found: dict[str, list[dict[str, Any]]] = {}
    def collect(value: Any) -> None:
        if isinstance(value, dict):
            name = value.get("field")
            if isinstance(name, str) and isinstance(value.get("type"), str):
                found.setdefault(name, []).append(value)
            for child in value.values():
                collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)
    collect(roots[0].get("fields", []))
    return found


def _fourcc(code: int) -> str | None:
    raw = code.to_bytes(4, "big")
    return raw.decode("ascii") if all(0x20 <= byte <= 0x7E for byte in raw) else None


def build_evidence(pe_path: Path = DEFAULT_PE,
                   initializer_ida_path: Path = DEFAULT_INITIALIZER_IDA,
                   registry_ida_path: Path = DEFAULT_REGISTRY_IDA,
                   lookup_ida_path: Path = DEFAULT_LOOKUP_IDA,
                   engine_decomp_path: Path = DEFAULT_ENGINE_DECOMP,
                   schema_path: Path = DEFAULT_SCHEMA) -> dict[str, Any]:
    pe_bytes = pe_path.read_bytes()
    pe_sha = hashlib.sha256(pe_bytes).hexdigest()
    if pe_sha != EXPECTED_PE_SHA256:
        raise ValueError(f"PE hash mismatch: {pe_sha}")
    pe = pefile.PE(data=pe_bytes, fast_load=True)
    initializer_ida = load_json(initializer_ida_path)
    registry_ida = load_json(registry_ida_path)
    lookup_ida = load_json(lookup_ida_path)
    schema = load_json(schema_path)
    engine_lines = engine_decomp_path.read_text(encoding="utf-8").splitlines()

    parent = _find_record(initializer_ida, REGISTRY_FUNCTION)
    if str(parent.get("function_start_va", "")).lower() != REGISTRY_FUNCTION:
        raise ValueError("IDA record does not resolve to the expected registry initializer")
    registry_decomp = parent["decompilation"]
    call_matches = list(CALL_RE.finditer(registry_decomp))
    if len(call_matches) != registry_decomp.count("sub_14080D1A0("):
        raise ValueError("not every metadata registration call was parsed")

    registrations: list[dict[str, Any]] = []
    by_name: dict[str, list[dict[str, Any]]] = {}
    for ordinal, match in enumerate(call_matches):
        local, field_va_raw, code_raw = match.groups()
        field_va, code = int(field_va_raw, 16), int(code_raw)
        name = _pe_string(pe, pe_bytes, field_va)
        row = {
            "ordinal": ordinal,
            "initializer_local": local.strip(),
            "field_name_va": hex(field_va),
            "field_name": name,
            "metadata_code_u32": code,
            "metadata_code_hex": f"0x{code:08x}",
            "metadata_code_be_ascii": _fourcc(code),
        }
        registrations.append(row)
        by_name.setdefault(name, []).append(row)

    schema_by_name = _schema_fields(schema)
    all_member_names = sorted({name for names in RULE_MEMBERS.values() for name in names})
    member_crosswalk: dict[str, list[dict[str, Any]]] = {}
    for name in all_member_names:
        metadata_rows = by_name.get(name, [])
        schema_rows = schema_by_name.get(name, [])
        if not metadata_rows or not schema_rows:
            raise ValueError(f"missing schema or metadata registration for rlvi field: {name}")
        member_crosswalk[name] = []
        for meta in metadata_rows:
            member_crosswalk[name].append({
                **meta,
                "schema_path": "advanced\\ranking level info.xml / id=rlvi / ranking_level_info[*]",
                "schema_fields": [
                    {key: item[key] for key in ("name", "type", "hint", "raw_name", "database_table_type") if key in item}
                    for item in schema_rows
                ],
            })

    runtime_refs: dict[str, list[int]] = {}
    code_to_name = {row["metadata_code_u32"]: name for name, rows in member_crosswalk.items() for row in rows}
    for code, name in code_to_name.items():
        needle = str(code)
        runtime_refs[name] = [lineno for lineno, line in enumerate(engine_lines, 1) if needle in line]

    registration_helper = _find_record(registry_ida, REGISTRATION_HELPER)
    lookup_body = _find_record(lookup_ida, LOOKUP_BODY)
    lookup_thunk = _find_record(lookup_ida, LOOKUP_THUNK)
    registration_text = registration_helper["decompilation"]
    lookup_text = lookup_body["decompilation"]
    if "*(_DWORD *)(*(_QWORD *)a1 + 12LL) = a3;" not in registration_text:
        raise ValueError("registration helper no longer stores the code at descriptor +12")
    if "sub_14080DF60(v4 + 16, v10, &v11);" not in registration_text:
        raise ValueError("registration helper no longer inserts the code into the metadata tree")
    if ("v4 += 16" not in lookup_text
            or "*(_DWORD *)v4 != a2" not in lookup_text
            or "(v4 + 8)" not in lookup_text):
        raise ValueError("lookup helper no longer shows 16-byte keyed entries with value pointer +8")
    if "return sub_143886870();" not in lookup_thunk["decompilation"]:
        raise ValueError("field lookup thunk/body relationship changed")

    crosswalk_rules: dict[str, Any] = {}
    for rule_id, names in RULE_MEMBERS.items():
        crosswalk_rules[rule_id] = {
            "schema_path": "advanced\\ranking level info.xml / id=rlvi / ranking_level_info[*]",
            "members": [
                {
                    "field_name": name,
                    "metadata_codes": member_crosswalk[name],
                    "runtime_consumer_lines_in_sub_14093d3e0": runtime_refs[name],
                }
                for name in names
            ],
        }

    def refs(names: tuple[str, ...]) -> dict[str, list[int]]:
        return {name: runtime_refs[name] for name in names}

    return {
        "schema_version": 1,
        "evidence_level": "L3",
        "pe_sha256": pe_sha,
        "sources": {
            "metadata_registry_hexrays": str(registry_ida_path.relative_to(ROOT)),
            "metadata_initializer_hexrays": str(initializer_ida_path.relative_to(ROOT)),
            "field_lookup_hexrays": str(lookup_ida_path.relative_to(ROOT)),
            "engine_rule_evaluator_decompilation": str(engine_decomp_path.relative_to(ROOT)),
            "rlvi_schema": str(schema_path.relative_to(ROOT)),
        },
        "metadata_registry": {
            "initializer_va": REGISTRY_FUNCTION,
            "registration_helper_va": REGISTRATION_HELPER,
            "field_registration_call_count": len(registrations),
            "registration_helper_code_storage_offset": 12,
            "registration_helper_inserts_code_into_metadata_tree": True,
            "metadata_registrations": registrations,
        },
        "runtime_field_vector": {
            "lookup_thunk_va": LOOKUP_THUNK,
            "lookup_body_va": LOOKUP_BODY,
            "consumer_va": RULE_EVALUATOR,
            "entry_stride_bytes": 16,
            "metadata_key_u32_offset": 0,
            "value_wrapper_pointer_offset": 8,
            "lookup_body_evidence": "linear 16-byte stride; compare DWORD at entry+0 to requested key; return QWORD at entry+8",
            "field_values_are_dynamic_keyed_entries_not_fixed_rlvi_struct_members": True,
            "per_member_fixed_cpp_object_offset": None,
        },
        "rule_crosswalk": crosswalk_rules,
        "consumer_line_refs": {
            "level_top_bottom": refs(("level", "top_level", "bottom_level")),
            "number_teams_and_stage_count_selectors": refs(("number_teams",) + tuple(f"count_teams_from_stage_{n}" for n in range(1, 7))),
            "stage_name_resolution": refs(("main_stage_name", "sub_stage_name", "competition", "requirements")),
        },
        "engine_semantics": {
            "REQ-TEAMS-RANKING": (
                "sub_14093D3E0 uses the ntms field value as the explicit ranking-level team-count candidate. "
                "For cts1..cts6 entries it resolves each stage selector (value wrapper vtable +64), indexes "
                "the stage array, calls the stage value method at +392, and accumulates returned counts; the "
                "caller compares the resulting ranking total with the actual team vector count."
            ),
            "REQ-RANKING-STAGE-RESOLVE": (
                "sub_14093D3E0 looks up mnsn and sbsn entries and resolves their values through the stage-name "
                "conversion/lookup helpers; comp and strq are also directly referenced in the same evaluator. "
                "Separate stage vtable selector census remains in the ranking-stage resolver chain."
            ),
        },
        "mapping_boundary": {
            "status": "L3 dynamic field key, runtime lookup layout, and schema semantics crosswalked",
            "fourcc_scope": "metadata field key used by the rule-group runtime map; not asserted to be a DB PROPERTY_MAP leaf property",
            "fixed_struct_member_offsets": "not applicable/recovered; evaluator iterates a dynamic key/value vector",
            "l4_status": "0; static reverse engineering only",
        },
    }


def selftest(data: dict[str, Any]) -> list[tuple[str, bool]]:
    registered = data["metadata_registry"]["metadata_registrations"]
    by_name = {row["field_name"]: row for row in registered}
    expected = {
        "number_teams": "ntms",
        "level": "levl",
        "top_level": "tplv",
        "bottom_level": "btlv",
        "main_stage_name": "mnsn",
        "sub_stage_name": "sbsn",
        "competition": "comp",
        "type": "type",
        "requirements": "strq",
    }
    expected.update({f"count_teams_from_stage_{n}": f"cts{n}" for n in range(1, 7)})
    rule_refs = {member["field_name"]: member["runtime_consumer_lines_in_sub_14093d3e0"]
                 for rule in data["rule_crosswalk"].values() for member in rule["members"]}
    return [
        ("expected_pe_hash", data["pe_sha256"] == EXPECTED_PE_SHA256),
        ("registration_count_1236", data["metadata_registry"]["field_registration_call_count"] == 1236 and len(registered) == 1236),
        ("all_rlvi_metadata_keys", all(name in by_name and by_name[name]["metadata_code_be_ascii"] == code for name, code in expected.items())),
        ("all_target_codes_consumed", all(rule_refs.get(name) for name in expected)),
        ("dynamic_entry_layout_16_0_8", data["runtime_field_vector"]["entry_stride_bytes"] == 16 and data["runtime_field_vector"]["metadata_key_u32_offset"] == 0 and data["runtime_field_vector"]["value_wrapper_pointer_offset"] == 8),
        ("no_fixed_member_offset_claim", data["runtime_field_vector"]["per_member_fixed_cpp_object_offset"] is None and data["mapping_boundary"]["fixed_struct_member_offsets"].startswith("not applicable")),
        ("code_stored_and_registered", data["metadata_registry"]["registration_helper_code_storage_offset"] == 12 and data["metadata_registry"]["registration_helper_inserts_code_into_metadata_tree"]),
        ("l4_zero", data["mapping_boundary"]["l4_status"].startswith("0;")),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build L3 rlvi XML-member to runtime field-code crosswalk.",
                                     epilog="The +0/+8 offsets are dynamic entry-layout offsets, not fixed rlvi object members; L4=0.")
    parser.add_argument("--pe", type=Path, default=DEFAULT_PE, help="read-only editor.exe used for field-name strings")
    parser.add_argument("--initializer-ida-json", type=Path, default=DEFAULT_INITIALIZER_IDA, help="IDA decompilation JSON containing sub_140F968A0")
    parser.add_argument("--registry-ida-json", type=Path, default=DEFAULT_REGISTRY_IDA, help="IDA metadata registration helper JSON")
    parser.add_argument("--lookup-ida-json", type=Path, default=DEFAULT_LOOKUP_IDA, help="IDA runtime lookup helper JSON")
    parser.add_argument("--engine-decomp", type=Path, default=DEFAULT_ENGINE_DECOMP, help="sub_14093D3E0 Hex-Rays text")
    parser.add_argument("--schema-json", type=Path, default=DEFAULT_SCHEMA, help="rule_groups schema JSON")
    parser.add_argument("--json", nargs="?", const=str(DEFAULT_JSON), metavar="PATH", help="write machine-readable evidence under worktree")
    parser.add_argument("--dump", nargs="?", const="summary", metavar="FIELD", help="print summary or one rlvi field crosswalk")
    parser.add_argument("--selftest", action="store_true", help="check field codes, direct consumers, vector layout, and L4 boundary")
    args = parser.parse_args(argv)
    try:
        paths = {
            "pe_path": _safe_input(str(args.pe), DEFAULT_PE),
            "initializer_ida_path": _safe_input(str(args.initializer_ida_json), DEFAULT_INITIALIZER_IDA),
            "registry_ida_path": _safe_input(str(args.registry_ida_json), DEFAULT_REGISTRY_IDA),
            "lookup_ida_path": _safe_input(str(args.lookup_ida_json), DEFAULT_LOOKUP_IDA),
            "engine_decomp_path": _safe_input(str(args.engine_decomp), DEFAULT_ENGINE_DECOMP),
            "schema_path": _safe_input(str(args.schema_json), DEFAULT_SCHEMA),
        }
        data = build_evidence(**paths)
        if args.dump is not None:
            if args.dump == "summary":
                print(json.dumps({key: value for key, value in data.items() if key not in {"metadata_registry", "rule_crosswalk"}}, indent=2, ensure_ascii=False))
            else:
                row = next((member for rule in data["rule_crosswalk"].values() for member in rule["members"] if member["field_name"] == args.dump), None)
                if row is None:
                    print(f"unknown rlvi field: {args.dump}", file=sys.stderr)
                    return 1
                print(json.dumps(row, indent=2, ensure_ascii=False))
        if args.json is not None:
            out = _safe_output(args.json, DEFAULT_JSON)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"wrote {out}")
        if args.selftest:
            tests = selftest(data)
            for name, ok in tests:
                print(f"{'PASS' if ok else 'FAIL'} {name}")
            return 0 if all(ok for _, ok in tests) else 1
        if args.dump is None and args.json is None:
            print(json.dumps({"registered_field_count": data["metadata_registry"]["field_registration_call_count"], "status": data["mapping_boundary"]["status"]}, indent=2))
        return 0
    except (OSError, ValueError, KeyError, pefile.PEFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
