#!/usr/bin/env python3
"""Triage the only observed code references to the two .reloc-run end qwords.

This is a bounded L3 static check, not a claim that the pointer runs are arrays
or that all possible indirect/runtime uses have been excluded.

Examples:
  py -V:3.12 -I scripts/b52_reloc_boundary_refs.py --help
  py -V:3.12 -I scripts/b52_reloc_boundary_refs.py --selftest --json
  py -V:3.12 -I scripts/b52_reloc_boundary_refs.py --dump
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any

import capstone
from capstone import x86_const
import pefile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PE = ROOT / "input" / "editor.exe"
DEFAULT_JSON = ROOT / "reports" / "editor_gen" / "b52_evidence" / "reloc_end_boundary_refs.json"
EXPECTED_PE_SHA256 = "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"
IMAGE_BASE = 0x140000000
ARRAYS = (
    {"name": "reloc_run_c", "start_va": 0x1421A8900, "end_va_exclusive": 0x1421ABB28, "pointer_count": 1605},
    {"name": "reloc_run_d", "start_va": 0x1429550F0, "end_va_exclusive": 0x142958480, "pointer_count": 1650},
)
EXPECTED_REFERENCES = {
    0x1421ABB28: {"source_va": 0x141F54CDA, "mnemonic": "lea"},
    0x142958480: {"source_va": 0x143BF09A3, "mnemonic": "add"},
}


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


def _section_for(pe: pefile.PE, va: int) -> pefile.SectionStructure | None:
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    for section in pe.sections:
        if section.VirtualAddress <= rva < section.VirtualAddress + max(section.Misc_VirtualSize, section.SizeOfRawData):
            return section
    return None


def _section_name(section: pefile.SectionStructure | None) -> str | None:
    return section.Name.rstrip(b"\0").decode("ascii", "replace") if section else None


def _runtime_owner(pe: pefile.PE, va: int) -> dict[str, str] | None:
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    for row in getattr(pe, "DIRECTORY_ENTRY_EXCEPTION", []):
        begin, end = row.struct.BeginAddress, row.struct.EndAddress
        if begin <= rva < end:
            return {"start_va": hex(pe.OPTIONAL_HEADER.ImageBase + begin),
                    "end_va_exclusive": hex(pe.OPTIONAL_HEADER.ImageBase + end)}
    return None


def build_evidence(pe_path: Path = DEFAULT_PE) -> dict[str, Any]:
    raw = pe_path.read_bytes()
    pe_hash = hashlib.sha256(raw).hexdigest()
    if pe_hash != EXPECTED_PE_SHA256:
        raise ValueError(f"PE hash mismatch: {pe_hash}")
    pe = pefile.PE(data=raw, fast_load=False)
    base = pe.OPTIONAL_HEADER.ImageBase
    by_end = {row["end_va_exclusive"]: row for row in ARRAYS}
    if len(by_end) != 2:
        raise ValueError("duplicate .reloc end boundary")

    boundary_rows = []
    for row in ARRAYS:
        if (row["end_va_exclusive"] - row["start_va"]) // 8 != row["pointer_count"]:
            raise ValueError(f"pointer count mismatch for {row['name']}")
        offset = pe.get_offset_from_rva(row["end_va_exclusive"] - base)
        value = struct.unpack_from("<Q", raw, offset)[0]
        boundary_rows.append({
            **{key: hex(value) if key in {"start_va", "end_va_exclusive"} else value for key, value in row.items()},
            "boundary_qword_value": hex(value),
            "boundary_qword_value_is_executable_va": bool(_section_for(pe, value) and _section_for(pe, value).Characteristics & 0x20000000),
            "boundary_section": _section_name(_section_for(pe, row["end_va_exclusive"])),
        })

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    md.skipdata = True
    references: list[dict[str, Any]] = []
    for section in pe.sections:
        if not section.Characteristics & 0x20000000:
            continue
        section_name = _section_name(section)
        start = base + section.VirtualAddress
        data = raw[section.PointerToRawData:section.PointerToRawData + section.SizeOfRawData]
        for insn in md.disasm(data, start):
            if insn.id == 0:
                continue
            for operand_index, operand in enumerate(insn.operands):
                if operand.type != x86_const.X86_OP_MEM or operand.mem.base != x86_const.X86_REG_RIP:
                    continue
                target = insn.address + insn.size + operand.mem.disp
                if target not in by_end:
                    continue
                owner = _runtime_owner(pe, insn.address)
                references.append({
                    "array": by_end[target]["name"],
                    "boundary_va": hex(target),
                    "source_va": hex(insn.address),
                    "instruction_bytes": insn.bytes.hex(),
                    "instruction": f"{insn.mnemonic} {insn.op_str}".strip(),
                    "operand_index": operand_index,
                    "reference_kind": "address_materialization" if insn.mnemonic == "lea" else "rip_relative_memory_operand",
                    "source_section": section_name,
                    "runtime_function_owner": owner,
                })
    references.sort(key=lambda row: int(row["source_va"], 16))

    literal_qword_hits = []
    for row in ARRAYS:
        needle = struct.pack("<Q", row["end_va_exclusive"])
        positions = []
        pos = 0
        while True:
            pos = raw.find(needle, pos)
            if pos < 0:
                break
            positions.append(pos)
            pos += 1
        literal_qword_hits.append({"array": row["name"], "boundary_va": hex(row["end_va_exclusive"]),
                                  "count": len(positions), "file_offsets": [hex(value) for value in positions[:16]]})

    return {
        "schema_version": 1,
        "tool": "scripts/b52_reloc_boundary_refs.py",
        "evidence_level": "L3",
        "pe_sha256": pe_hash,
        "scan_method": "Capstone linear sweep with skipdata over every PE section marked executable; match RIP-relative memory operands to the two exact .reloc end-exclusive VAs.",
        "arrays": boundary_rows,
        "rip_relative_code_references": references,
        "reference_count": len(references),
        "literal_qword_searches": literal_qword_hits,
        "interpretation": "The two observed end-boundary references are one LEA address-materialization and one ADD memory operand. These isolated sites do not establish iteration over either preceding pointer run, array identity, or exclusion of indirect/runtime-constructed use.",
        "limitations": [
            "Executable-section linear sweep is heuristic and does not prove absence of indirect or runtime-constructed references.",
            "A reference to an end-exclusive address alone does not identify the preceding range as an array.",
            "No RTTI COL/type association or 59+9 validator identity is established for either .reloc run.",
        ],
        "l4_status": "0; static reverse engineering only",
    }


def selftest(data: dict[str, Any]) -> list[tuple[str, bool]]:
    arrays = {int(row["end_va_exclusive"], 16): row for row in data["arrays"]}
    refs = {int(row["boundary_va"], 16): row for row in data["rip_relative_code_references"]}
    return [
        ("expected_pe_hash", data["pe_sha256"] == EXPECTED_PE_SHA256),
        ("two_reloc_runs_and_exact_counts", len(arrays) == 2 and arrays[0x1421ABB28]["pointer_count"] == 1605 and arrays[0x142958480]["pointer_count"] == 1650),
        ("boundary_words_not_executable_vas", arrays[0x1421ABB28]["boundary_qword_value"] == "0xfe01366c300fffff" and arrays[0x142958480]["boundary_qword_value"] == "0x2192f374" and all(not row["boundary_qword_value_is_executable_va"] for row in arrays.values())),
        ("only_two_direct_rip_relative_boundary_refs", data["reference_count"] == 2 and set(refs) == set(EXPECTED_REFERENCES)),
        ("run_c_end_ref_is_lea_without_pe_unwind_owner", refs[0x1421ABB28]["source_va"] == hex(EXPECTED_REFERENCES[0x1421ABB28]["source_va"]) and refs[0x1421ABB28]["instruction"].startswith("lea ") and refs[0x1421ABB28]["runtime_function_owner"] is None),
        ("run_d_end_ref_is_add_without_pe_unwind_owner", refs[0x142958480]["source_va"] == hex(EXPECTED_REFERENCES[0x142958480]["source_va"]) and refs[0x142958480]["instruction"].startswith("add ") and refs[0x142958480]["runtime_function_owner"] is None),
        ("l4_zero", data["l4_status"].startswith("0;")),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Triage code references to the two .reloc pointer-run end boundaries.",
                                     epilog="L3 bounded static evidence only; no array or validator identity is inferred; L4=0.")
    parser.add_argument("--pe", type=Path, default=DEFAULT_PE, help="read-only editor.exe path under worktree")
    parser.add_argument("--json", nargs="?", const=str(DEFAULT_JSON), metavar="PATH", help="write evidence JSON under worktree")
    parser.add_argument("--dump", action="store_true", help="print full evidence object")
    parser.add_argument("--selftest", action="store_true", help="verify PE hash, boundary references, and interpretation limits")
    args = parser.parse_args(argv)
    try:
        data = build_evidence(_safe_input(str(args.pe), DEFAULT_PE))
        if args.dump:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        if args.json is not None:
            output = _safe_output(args.json, DEFAULT_JSON)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"wrote {output}")
        if args.selftest:
            tests = selftest(data)
            for name, passed in tests:
                print(f"{'PASS' if passed else 'FAIL'} {name}")
            return 0 if all(passed for _, passed in tests) else 1
        if not args.dump and args.json is None:
            print(json.dumps({"reference_count": data["reference_count"], "rip_relative_code_references": data["rip_relative_code_references"], "interpretation": data["interpretation"]}, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, struct.error, pefile.PEFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
