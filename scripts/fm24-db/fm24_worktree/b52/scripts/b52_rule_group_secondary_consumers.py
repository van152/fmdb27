#!/usr/bin/env python3
"""Identify secondary consumers of registered metadata keys outside the primary ranking evaluator (L3).

This records direct key-compare sites for ntm2/msn2/sbs2 without promoting
these consumers to additional validator rules. Exact behavior remains bounded
where the current schema or evaluator linkage does not establish it.

Examples:
  py -V:3.12 -I scripts/b52_rule_group_secondary_consumers.py --help
  py -V:3.12 -I scripts/b52_rule_group_secondary_consumers.py --selftest --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

import capstone
import pefile
from capstone.x86 import X86_OP_IMM, X86_OP_MEM

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PE = ROOT / "input" / "editor.exe"
DEFAULT_FIELD_METADATA = ROOT / "reports" / "editor_gen" / "b52_evidence" / "rule_group_field_metadata.json"
DEFAULT_SCHEMA = ROOT / "reports" / "editor_schema" / "rule_groups.json"
DEFAULT_JSON = ROOT / "reports" / "editor_gen" / "b52_evidence" / "rule_group_secondary_consumers.json"
EXPECTED_PE_SHA256 = "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"

# The addresses are exact PE RUNTIME_FUNCTION starts observed in IDA 9.4.
CONSUMER_SPECS: dict[int, dict[str, Any]] = {
    0x140D3E5E0: {
        "end_va": 0x140D40C3C,
        "field_names": ("main_stage_name_2", "sub_stage_name_2"),
        "hexrays_shape": (
            "Hex-Rays shows linear scans of 16-byte entries, comparing the DWORD at entry+0; "
            "the matching value wrapper is read from entry+8."
        ),
    },
    0x1409208F0: {
        "end_va": 0x1409234C5,
        "field_names": ("sub_stage_name_2",),
        "hexrays_shape": (
            "Hex-Rays shows a 16-byte entry scan comparing the DWORD at entry+0 and reading "
            "the matched QWORD at entry+8."
        ),
    },
    0x140AD8010: {
        "end_va": 0x140ADC7D0,
        "field_names": ("number_teams_2",),
        "hexrays_shape": (
            "Hex-Rays shows a 16-byte entry scan comparing the DWORD at entry+0 and reading "
            "the matched QWORD at entry+8."
        ),
    },
}
EXPECTED_COMPARE_COUNTS = {
    (0x140D3E5E0, "main_stage_name_2"): 4,
    (0x140D3E5E0, "sub_stage_name_2"): 4,
    (0x1409208F0, "sub_stage_name_2"): 1,
    (0x140AD8010, "number_teams_2"): 2,
}
HEX_RAYS_EXCERPTS = {
    (0x140D3E5E0, "main_stage_name_2"): (
        "while (*(_DWORD *)v80 != 1836281394) { v80 += 16; "
        "if (v80 == v81) goto LABEL_138; } ... v79 = *(__int64 **)(v80 + 8);"
    ),
    (0x140D3E5E0, "sub_stage_name_2"): (
        "while (*(_DWORD *)v84 != 1935831858) { v84 += 16; "
        "if (v84 == v85) goto LABEL_147; } ... v87 = *(__int64 **)(v84 + 8);"
    ),
    (0x1409208F0, "sub_stage_name_2"): (
        "while (*(_DWORD *)v87 != 1935831858) { v87 += 16; "
        "if (v87 == v88) goto LABEL_238; } ... v92 = *(__int64 **)(v87 + 8);"
    ),
    (0x140AD8010, "number_teams_2"): (
        "while (*(_DWORD *)v86 != 1853123890) { v86 += 16; "
        "if (v86 == v81) ... } ... v88 = *(__int64 **)(v80 + 8);"
    ),
}
GENERIC_STRING_ERROR_VA = 0x141906BEE
GENERIC_STRING_ERROR = "could not find value for string"


def _safe_input(raw: str | None, default: Path) -> Path:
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


def _runtime_owners(pe: pefile.PE, image_base: int) -> dict[int, tuple[int, int]]:
    owners: dict[int, tuple[int, int]] = {}
    for entry in getattr(pe, "DIRECTORY_ENTRY_EXCEPTION", []):
        start = image_base + entry.struct.BeginAddress
        end = image_base + entry.struct.EndAddress
        owners[start] = (start, end)
    return owners


def _section_for_va(pe: pefile.PE, image_base: int, va: int) -> tuple[str | None, int | None]:
    rva = va - image_base
    for section in pe.sections:
        start = section.VirtualAddress
        end = start + max(section.Misc_VirtualSize, section.SizeOfRawData)
        if start <= rva < end:
            name = section.Name.rstrip(b"\0").decode("ascii", "replace")
            return name, section.Characteristics
    return None, None


def _read_ascii(pe: pefile.PE, raw: bytes, image_base: int, va: int) -> str:
    offset = pe.get_offset_from_rva(va - image_base)
    end = raw.find(b"\0", offset, min(len(raw), offset + 2048))
    if end < 0:
        raise ValueError(f"unterminated ASCII string at {va:#x}")
    return raw[offset:end].decode("ascii")


def _schema_field_rows(value: Any, path: str = "$") -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if isinstance(value, dict):
        if value.get("field") == "number_teams_2" and isinstance(value.get("type"), str):
            rows.append({
                "schema_path": path,
                "field": value["field"],
                "name": value.get("name"),
                "type": value.get("type"),
                "raw_name": value.get("raw_name"),
                "hint": value.get("hint"),
                "min_value": value.get("min_value"),
                "max_value": value.get("max_value"),
                "default_value": value.get("default_value"),
                "dependencies": value.get("dependencies", []),
            })
        for key, child in value.items():
            rows.extend(_schema_field_rows(child, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            rows.extend(_schema_field_rows(child, f"{path}[{index}]"))
    return rows


def build_evidence(pe_path: Path = DEFAULT_PE,
                   field_metadata_path: Path = DEFAULT_FIELD_METADATA,
                   schema_path: Path = DEFAULT_SCHEMA) -> dict[str, Any]:
    raw = pe_path.read_bytes()
    pe_sha = hashlib.sha256(raw).hexdigest()
    if pe_sha != EXPECTED_PE_SHA256:
        raise ValueError(f"PE hash mismatch: {pe_sha}")
    pe = pefile.PE(data=raw, fast_load=False)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    metadata = json.loads(field_metadata_path.read_text(encoding="utf-8"))
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    if metadata.get("pe_sha256") != pe_sha:
        raise ValueError("field metadata PE hash does not match editor.exe")

    expected_codes = {
        "main_stage_name_2": "msn2",
        "sub_stage_name_2": "sbs2",
        "number_teams_2": "ntm2",
    }
    registrations = metadata["metadata_registry"]["metadata_registrations"]
    registered: dict[str, dict[str, Any]] = {}
    for name, code in expected_codes.items():
        matches = [row for row in registrations if row["field_name"] == name]
        if len(matches) != 1 or matches[0]["metadata_code_be_ascii"] != code:
            raise ValueError(f"expected one registration {name}->{code}")
        registered[name] = matches[0]

    owners = _runtime_owners(pe, image_base)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    consumer_rows: dict[int, dict[str, Any]] = {}
    field_consumers: dict[str, list[dict[str, Any]]] = {name: [] for name in expected_codes}
    for function_va, spec in CONSUMER_SPECS.items():
        owner = owners.get(function_va)
        if owner != (function_va, spec["end_va"]):
            raise ValueError(f"unexpected PE runtime owner for {function_va:#x}: {owner}")
        start_rva, end_rva = function_va - image_base, spec["end_va"] - image_base
        code_bytes = pe.get_data(start_rva, end_rva - start_rva)
        if len(code_bytes) != end_rva - start_rva:
            raise ValueError(f"short code range for {function_va:#x}")
        names = tuple(spec["field_names"])
        codes = {name: int(registered[name]["metadata_code_u32"]) for name in names}
        comparisons: dict[str, list[dict[str, Any]]] = {name: [] for name in names}
        for insn in md.disasm(code_bytes, function_va):
            if insn.mnemonic != "cmp" or len(insn.operands) < 2:
                continue
            left, right = insn.operands[0], insn.operands[1]
            if left.type != X86_OP_MEM or left.size != 4 or right.type != X86_OP_IMM:
                continue
            imm = right.imm & 0xFFFFFFFF
            for name, value in codes.items():
                if imm == value:
                    section, characteristics = _section_for_va(pe, image_base, insn.address)
                    row = {
                        "instruction_va": hex(insn.address),
                        "mnemonic": insn.mnemonic,
                        "operand_text": insn.op_str,
                        "bytes": insn.bytes.hex(),
                        "metadata_key": expected_codes[name],
                        "section": section,
                        "section_characteristics": hex(characteristics) if characteristics is not None else None,
                        "runtime_function_owner": {"start_va": hex(owner[0]), "end_va": hex(owner[1])},
                    }
                    comparisons[name].append(row)
                    field_consumers[name].append({
                        "function_va": hex(function_va),
                        "runtime_range": {"start_va": hex(owner[0]), "end_va": hex(owner[1])},
                        "ida_hexrays_shape": spec["hexrays_shape"],
                        "ida_hexrays_excerpt": HEX_RAYS_EXCERPTS[(function_va, name)],
                        "comparison_instruction": row,
                    })
        for name in names:
            expected_count = EXPECTED_COMPARE_COUNTS[(function_va, name)]
            if len(comparisons[name]) != expected_count:
                raise ValueError(
                    f"{name} comparison count in {function_va:#x}: {len(comparisons[name])} != {expected_count}"
                )
        consumer_rows[function_va] = {
            "function_va": hex(function_va),
            "runtime_range": {"start_va": hex(owner[0]), "end_va": hex(owner[1])},
            "section": _section_for_va(pe, image_base, function_va)[0],
            "metadata_fields": list(names),
            "hexrays_shape": spec["hexrays_shape"],
            "direct_key_compare_counts": {name: len(comparisons[name]) for name in names},
        }

    schema_rows = _schema_field_rows(schema)
    if len(schema_rows) != 1:
        raise ValueError(f"expected one number_teams_2 schema field, got {len(schema_rows)}")
    schema_by_name = {
        "number_teams_2": schema_rows,
        "main_stage_name_2": [],
        "sub_stage_name_2": [],
    }
    error_text = _read_ascii(pe, raw, image_base, GENERIC_STRING_ERROR_VA)
    if error_text != GENERIC_STRING_ERROR:
        raise ValueError(f"unexpected generic string error text: {error_text!r}")

    field_rows = {}
    for name, code in expected_codes.items():
        field_rows[name] = {
            "registered_metadata_key": code,
            "metadata_code_u32": registered[name]["metadata_code_u32"],
            "registration_ordinal": registered[name]["ordinal"],
            "schema_matches": schema_by_name[name],
            "consumer_functions": [
                row for row in field_consumers[name]
            ],
            "direct_key_compare_count": len(field_consumers[name]),
        }
    return {
        "schema_version": 1,
        "evidence_level": "L3; static PE bytes, PE unwind ranges, schema, and bounded Hex-Rays observations",
        "pe_sha256": pe_sha,
        "sources": {
            "field_metadata": str(field_metadata_path.relative_to(ROOT)),
            "schema": str(schema_path.relative_to(ROOT)),
            "ida_replay": (
                "IDADIR=<ida-root> Professional 9.4; PYTHONPATH="
                "<ida-root> Professional 9.4\\idalib\\python; "
                "py -V:3.12 scripts/b52_vtable_ida.py --extra-va 0x140d3e5e0 "
                "--extra-va 0x1409208f0 --extra-va 0x140ad8010 --json tmp_b52/secondary_consumers_ida.json"
            ),
        },
        "runtime_entry_shape": {
            "stride_bytes": 16,
            "key_u32_offset": 0,
            "value_wrapper_pointer_offset": 8,
            "basis": "Hex-Rays shows entry += 16, compares DWORD at entry+0, and reads QWORD at entry+8; primary lookup body independently confirms the same layout.",
        },
        "consumer_functions": [consumer_rows[va] for va in sorted(consumer_rows)],
        "field_consumers": field_rows,
        "generic_error_context": {
            "function_va": "0x1409208f0",
            "ida_direct_error_helper_call_count": 3,
            "string_va": hex(GENERIC_STRING_ERROR_VA),
            "string": error_text,
            "attribution_to_sbs2_branch": False,
            "note": "This function contains a generic string-value diagnostic; no control-flow attribution to the sbs2 compare is asserted.",
        },
        "mapping_boundary": {
            "number_teams_2": "The current schema identifies this as the cup-fate-actions field 'Number Of Best Teams'; sub_140AD8010 directly compares the ntm2 key, but its broader business role is not fully recovered.",
            "main_stage_name_2_sub_stage_name_2": "msn2/sbs2 consumers are present in executable function bodies, but these names have no field definition in the current rule_groups schema; do not infer XML semantics from registration names alone.",
            "validator_rule_promotion": False,
            "ranking_rule_map_changed": False,
            "l4_status": "0; static reverse engineering only",
        },
    }


def selftest(data: dict[str, Any]) -> list[tuple[str, bool]]:
    fields = data["field_consumers"]
    actual_counts: dict[tuple[int, str], int] = {}
    for name, field in fields.items():
        for row in field["consumer_functions"]:
            key = (int(row["function_va"], 16), name)
            actual_counts[key] = actual_counts.get(key, 0) + 1
    expected_count_ok = all(actual_counts.get(key) == count for key, count in EXPECTED_COMPARE_COUNTS.items())
    instructions_ok = all(
        instruction["comparison_instruction"]["mnemonic"] == "cmp"
        and instruction["comparison_instruction"]["operand_text"].startswith("dword ptr [")
        and "+= 16" in instruction["ida_hexrays_excerpt"]
        and "+ 8)" in instruction["ida_hexrays_excerpt"]
        for field in fields.values()
        for instruction in field["consumer_functions"]
    )
    schema = fields["number_teams_2"]["schema_matches"]
    return [
        ("expected_pe_hash", data["pe_sha256"] == EXPECTED_PE_SHA256),
        ("registered_metadata_codes", {name: row["registered_metadata_key"] for name, row in fields.items()} == {
            "main_stage_name_2": "msn2", "sub_stage_name_2": "sbs2", "number_teams_2": "ntm2"}),
        ("expected_direct_key_compare_sites", expected_count_ok and sum(actual_counts.values()) == 11),
        ("compare_is_u32_memory_key_test", instructions_ok),
        ("all_consumers_have_pdata_owners", all(
            row["comparison_instruction"]["runtime_function_owner"]["start_va"] == row["function_va"]
            for field in fields.values() for row in field["consumer_functions"])),
        ("number_teams_2_schema_semantics", len(schema) == 1 and schema[0]["type"] == "integer" and schema[0]["hint"] == "Number of best teams to select"),
        ("secondary_stage_names_not_in_current_schema", not fields["main_stage_name_2"]["schema_matches"] and not fields["sub_stage_name_2"]["schema_matches"]),
        ("generic_error_not_attributed_to_sbs2", data["generic_error_context"]["string"] == GENERIC_STRING_ERROR and data["generic_error_context"]["attribution_to_sbs2_branch"] is False),
        ("no_validator_rule_promotion", data["mapping_boundary"]["validator_rule_promotion"] is False and data["mapping_boundary"]["ranking_rule_map_changed"] is False),
        ("l4_zero", data["mapping_boundary"]["l4_status"].startswith("0;")),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Find bounded L3 consumers of ntm2/msn2/sbs2 metadata keys without promoting them to validator rules.",
        epilog="Static PE/IDA/schema analysis only; secondary semantics remain bounded and L4=0.")
    parser.add_argument("--pe", type=Path, default=DEFAULT_PE, help="read-only editor.exe")
    parser.add_argument("--field-metadata-json", type=Path, default=DEFAULT_FIELD_METADATA, help="registered metadata key crosswalk")
    parser.add_argument("--schema-json", type=Path, default=DEFAULT_SCHEMA, help="rule_groups schema")
    parser.add_argument("--json", nargs="?", const=str(DEFAULT_JSON), metavar="PATH", help="write machine-readable evidence under the worktree")
    parser.add_argument("--selftest", action="store_true", help="verify PE key compares, schema boundary, and L4 status")
    args = parser.parse_args(argv)
    try:
        paths = {
            "pe_path": _safe_input(str(args.pe), DEFAULT_PE),
            "field_metadata_path": _safe_input(str(args.field_metadata_json), DEFAULT_FIELD_METADATA),
            "schema_path": _safe_input(str(args.schema_json), DEFAULT_SCHEMA),
        }
        data = build_evidence(**paths)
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
        if args.json is None:
            print(json.dumps({"status": "ok", "secondary_field_count": len(data["field_consumers"]), "key_compare_sites": sum(row["direct_key_compare_count"] for row in data["field_consumers"].values())}, indent=2))
        return 0
    except (OSError, ValueError, KeyError, pefile.PEFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
