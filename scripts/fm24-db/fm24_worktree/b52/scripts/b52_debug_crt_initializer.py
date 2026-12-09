#!/usr/bin/env python3
"""Identify the 762-entry .debug run used by the PE CRT initializer.

The tool verifies the two CRT import thunks, scans all executable sections for
direct thunk/IAT callsites, checks their bounds in sub_1447E7910, and records
the pointer/branch-shape census for the main initializer array. It is a static L3 classification, not a claim about the 640 validator
predicates or runtime behavior.

Examples:
  py -V:3.12 -I scripts/b52_debug_crt_initializer.py --help
  py -V:3.12 -I scripts/b52_debug_crt_initializer.py --selftest
  py -V:3.12 -I scripts/b52_debug_crt_initializer.py --json
  py -V:3.12 -I scripts/b52_debug_crt_initializer.py --dump
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import capstone
import pefile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PE = ROOT / "input" / "editor.exe"
DEFAULT_JSON = ROOT / "reports" / "editor_gen" / "b52_evidence" / "debug762_crt_initializer.json"
EXPECTED_PE_SHA256 = "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"
IMAGE_BASE = 0x140000000
INIT_FUNCTION = 0x1447E7910
INITTERM_THUNK = 0x141758BC0
INITTERM_E_THUNK = 0x141758BD0
INITTERM_IAT = 0x1419488D0
INITTERM_E_IAT = 0x1419488D8
MAIN_BEGIN = 0x141943E38
MAIN_END = 0x141945610
PREINIT_BEGIN = 0x141945638
PREINIT_END = 0x141945658
MAIN_RUN_START = 0x141943E40
MAIN_POINTER_COUNT = 762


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


def _mapped_bytes(pe: pefile.PE, raw: bytes, va: int, size: int) -> bytes:
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    offset = pe.get_offset_from_rva(rva)
    return raw[offset:offset + size]


def _runtime_function(pe: pefile.PE, va: int) -> tuple[int, int]:
    if not hasattr(pe, "DIRECTORY_ENTRY_EXCEPTION"):
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]])
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    for entry in pe.DIRECTORY_ENTRY_EXCEPTION:
        begin = entry.struct.BeginAddress
        end = entry.struct.EndAddress
        if begin <= rva < end:
            return pe.OPTIONAL_HEADER.ImageBase + begin, pe.OPTIONAL_HEADER.ImageBase + end
    raise ValueError(f"no PE RUNTIME_FUNCTION owner for {va:#x}")


def _instructions(pe: pefile.PE, raw: bytes, start: int, end: int) -> list[capstone.CsInsn]:
    code = _mapped_bytes(pe, raw, start, end - start)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    return list(md.disasm(code, start))


def _rip_target(insn: capstone.CsInsn, operand_index: int) -> int | None:
    operand = insn.operands[operand_index]
    if operand.type == capstone.x86_const.X86_OP_MEM and operand.mem.base == capstone.x86_const.X86_REG_RIP:
        return insn.address + insn.size + operand.mem.disp
    return None


def _arg_value_before(instructions: list[capstone.CsInsn], call_index: int, reg: int) -> int | None:
    for insn in reversed(instructions[max(0, call_index - 10):call_index]):
        if insn.mnemonic == "lea" and len(insn.operands) == 2 and insn.operands[0].type == capstone.x86_const.X86_OP_REG and insn.operands[0].reg == reg:
            return _rip_target(insn, 1)
        if insn.mnemonic == "mov" and len(insn.operands) == 2 and insn.operands[0].type == capstone.x86_const.X86_OP_REG and insn.operands[0].reg == reg:
            if insn.operands[1].type == capstone.x86_const.X86_OP_IMM:
                return insn.operands[1].imm & 0xFFFFFFFFFFFFFFFF
            return None
    return None


def _import_map(pe: pefile.PE) -> dict[int, dict[str, str]]:
    if not hasattr(pe, "DIRECTORY_ENTRY_IMPORT"):
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
    result: dict[int, dict[str, str]] = {}
    for descriptor in pe.DIRECTORY_ENTRY_IMPORT:
        dll = descriptor.dll.decode("ascii", "replace") if descriptor.dll else ""
        for item in descriptor.imports:
            if item.name:
                result[item.address] = {"dll": dll, "name": item.name.decode("ascii", "replace")}
    return result


def _thunk_import(pe: pefile.PE, raw: bytes, thunk_va: int, imports: dict[int, dict[str, str]]) -> dict[str, Any]:
    insns = _instructions(pe, raw, thunk_va, thunk_va + 16)
    if not insns or insns[0].mnemonic != "jmp":
        raise ValueError(f"expected import-jump thunk at {thunk_va:#x}")
    slot = _rip_target(insns[0], 0)
    if slot is None or slot not in imports:
        raise ValueError(f"thunk {thunk_va:#x} does not resolve to a PE import slot")
    return {
        "thunk_va": hex(thunk_va),
        "instruction": f"{insns[0].mnemonic} {insns[0].op_str}",
        "iat_slot_va": hex(slot),
        "import": imports[slot],
    }


def _global_initterm_reference_census(pe: pefile.PE, raw: bytes) -> dict[str, Any]:
    base = pe.OPTIONAL_HEADER.ImageBase
    target_thunks = {INITTERM_THUNK: "_initterm", INITTERM_E_THUNK: "_initterm_e"}
    target_iats = {INITTERM_IAT: "_initterm", INITTERM_E_IAT: "_initterm_e"}
    owners = sorted((base + row.struct.BeginAddress, base + row.struct.EndAddress)
                    for row in getattr(pe, "DIRECTORY_ENTRY_EXCEPTION", []))
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    md.skipdata = True
    direct_refs: list[dict[str, Any]] = []
    iat_refs: list[dict[str, Any]] = []
    for section in pe.sections:
        if not section.Characteristics & 0x20000000:
            continue
        section_name = _section_name(section)
        start_va = base + section.VirtualAddress
        data = raw[section.PointerToRawData:section.PointerToRawData + section.SizeOfRawData]
        for insn in md.disasm(data, start_va):
            if insn.id == 0 or insn.mnemonic not in ("call", "jmp"):
                continue
            target = None
            if insn.operands and insn.operands[0].type == capstone.x86_const.X86_OP_IMM:
                target = insn.operands[0].imm
            if target in target_thunks:
                owner = next((row for row in owners if row[0] <= insn.address < row[1]), None)
                direct_refs.append({
                    "source_va": hex(insn.address),
                    "instruction": f"{insn.mnemonic} {insn.op_str}",
                    "import": target_thunks[target],
                    "target_thunk_va": hex(target),
                    "source_section": section_name,
                    "runtime_function_owner": {"start_va": hex(owner[0]), "end_va": hex(owner[1])} if owner else None,
                })
            for operand in insn.operands:
                if operand.type != capstone.x86_const.X86_OP_MEM or operand.mem.base != capstone.x86_const.X86_REG_RIP:
                    continue
                iat = insn.address + insn.size + operand.mem.disp
                if iat not in target_iats:
                    continue
                iat_refs.append({
                    "source_va": hex(insn.address),
                    "instruction": f"{insn.mnemonic} {insn.op_str}",
                    "import": target_iats[iat],
                    "iat_slot_va": hex(iat),
                    "source_section": section_name,
                })
    direct_refs.sort(key=lambda row: int(row["source_va"], 16))
    iat_refs.sort(key=lambda row: int(row["source_va"], 16))
    return {
        "method": "Capstone linear sweep with skipdata over every PE section marked executable",
        "direct_call_or_jump_to_crt_thunks": direct_refs,
        "rip_relative_call_or_jump_to_iat_slots": iat_refs,
        "direct_reference_count": len(direct_refs),
        "iat_reference_count": len(iat_refs),
        "direct_references_all_owned_by_startup_function": bool(direct_refs) and all(
            row["runtime_function_owner"] is not None
            and row["runtime_function_owner"]["start_va"] == hex(INIT_FUNCTION)
            for row in direct_refs
        ),
        "limitation": "Linear-sweep absence only bounds direct thunk/IAT references; it does not exclude indirect calls or runtime-constructed addresses.",
    }


def _main_array_census(pe: pefile.PE, raw: bytes) -> dict[str, Any]:
    begin = MAIN_RUN_START
    end = MAIN_END
    section = _section_for(pe, begin)
    if _section_name(section) != ".debug":
        raise ValueError("main initializer pointer run is not in .debug")
    count = (end - begin) // 8
    if count != MAIN_POINTER_COUNT:
        raise ValueError(f"unexpected initializer pointer count: {count}")
    data = _mapped_bytes(pe, raw, begin, count * 8)
    pointers = list(struct.unpack(f"<{count}Q", data))
    unique = sorted(set(pointers))
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    rows: list[dict[str, Any]] = []
    for target in unique:
        target_section = _section_for(pe, target)
        code = _mapped_bytes(pe, raw, target, 96)
        insns = []
        for insn in md.disasm(code, target):
            insns.append(insn)
            if insn.mnemonic in ("ret", "retf", "int3", "jmp") or len(insns) >= 16:
                break
        tail = next((insn for insn in insns if insn.mnemonic == "jmp" and insn.operands and insn.operands[0].type == capstone.x86_const.X86_OP_IMM), None)
        rows.append({
            "target_va": hex(target),
            "occurrences": pointers.count(target),
            "target_section": _section_name(target_section),
            "first_instruction": insns[0].mnemonic if insns else "no_decode",
            "tail_jump_target_va": hex(tail.operands[0].imm) if tail else None,
            "tail_jump_section": _section_name(_section_for(pe, tail.operands[0].imm)) if tail else None,
        })
    tail_rows = [row for row in rows if row["tail_jump_target_va"]]
    return {
        "array_begin_va": hex(begin),
        "array_end_exclusive_va": hex(end),
        "pointer_count": count,
        "unique_target_count": len(unique),
        "target_section_counts": dict(Counter(row["target_section"] for row in rows)),
        "first_instruction_shapes": dict(Counter(row["first_instruction"] for row in rows)),
        "tail_jump_wrapper_count": len(tail_rows),
        "unique_tail_jump_destination_count": len({row["tail_jump_target_va"] for row in tail_rows}),
        "tail_jump_destination_sections": dict(Counter(row["tail_jump_section"] for row in tail_rows)),
        "sample_targets": rows[:16],
        "all_entries_are_pointer_values_in_rdata": len(unique) > 0 and all(row["target_section"] == ".rdata" for row in rows),
    }


def build_evidence(pe_path: Path = DEFAULT_PE) -> dict[str, Any]:
    raw = pe_path.read_bytes()
    pe_hash = hashlib.sha256(raw).hexdigest()
    if pe_hash != EXPECTED_PE_SHA256:
        raise ValueError(f"PE hash mismatch: {pe_hash}")
    pe = pefile.PE(data=raw, fast_load=False)
    imports = _import_map(pe)
    initterm = _thunk_import(pe, raw, INITTERM_THUNK, imports)
    initterm_e = _thunk_import(pe, raw, INITTERM_E_THUNK, imports)
    if initterm["iat_slot_va"] != hex(INITTERM_IAT) or initterm["import"]["name"] != "_initterm":
        raise ValueError("_initterm thunk/import mapping changed")
    if initterm_e["iat_slot_va"] != hex(INITTERM_E_IAT) or initterm_e["import"]["name"] != "_initterm_e":
        raise ValueError("_initterm_e thunk/import mapping changed")

    function_start, function_end = _runtime_function(pe, INIT_FUNCTION)
    instructions = _instructions(pe, raw, function_start, function_end)
    imports_by_thunk = {INITTERM_THUNK: initterm, INITTERM_E_THUNK: initterm_e}
    call_sites: list[dict[str, Any]] = []
    for index, insn in enumerate(instructions):
        if insn.mnemonic != "call" or not insn.operands or insn.operands[0].type != capstone.x86_const.X86_OP_IMM:
            continue
        target = insn.operands[0].imm
        if target not in imports_by_thunk:
            continue
        rcx = _arg_value_before(instructions, index, capstone.x86_const.X86_REG_RCX)
        rdx = _arg_value_before(instructions, index, capstone.x86_const.X86_REG_RDX)
        call_sites.append({
            "call_site_va": hex(insn.address),
            "thunk_va": hex(target),
            "import": imports_by_thunk[target]["import"]["name"],
            "first_argument_rcx": hex(rcx) if rcx is not None else None,
            "second_argument_rdx": hex(rdx) if rdx is not None else None,
            "range_bytes": rdx - rcx if rcx is not None and rdx is not None else None,
        })
    by_import = {row["import"]: row for row in call_sites}
    if "_initterm" not in by_import or "_initterm_e" not in by_import:
        raise ValueError("startup initializer calls were not recovered")
    main_call, preinit_call = by_import["_initterm"], by_import["_initterm_e"]
    if (main_call["first_argument_rcx"], main_call["second_argument_rdx"]) != (hex(MAIN_BEGIN), hex(MAIN_END)):
        raise ValueError("_initterm call bounds differ from the observed .debug range")
    if (preinit_call["first_argument_rcx"], preinit_call["second_argument_rdx"]) != (hex(PREINIT_BEGIN), hex(PREINIT_END)):
        raise ValueError("_initterm_e call bounds differ from the observed small initializer range")
    if (MAIN_END - (MAIN_BEGIN + 8)) // 8 != MAIN_POINTER_COUNT:
        raise ValueError("begin-minus-8 initializer sentinel arithmetic changed")

    section_row = next((section for section in pe.sections if _section_name(section) == ".debug"), None)
    if section_row is None:
        raise ValueError("missing .debug PE section")
    section = {
        "name": ".debug",
        "va_start": hex(pe.OPTIONAL_HEADER.ImageBase + section_row.VirtualAddress),
        "virtual_size": section_row.Misc_VirtualSize,
        "characteristics": hex(section_row.Characteristics),
        "executable": bool(section_row.Characteristics & 0x20000000),
    }
    preinit_count = (PREINIT_END - PREINIT_BEGIN) // 8
    preinit_data = _mapped_bytes(pe, raw, PREINIT_BEGIN, PREINIT_END - PREINIT_BEGIN)
    preinit_targets = list(struct.unpack(f"<{preinit_count}Q", preinit_data))
    main_census = _main_array_census(pe, raw)
    global_crt_refs = _global_initterm_reference_census(pe, raw)
    startup_sites = {row["call_site_va"]: row for row in call_sites}
    for row in global_crt_refs["direct_call_or_jump_to_crt_thunks"]:
        row["startup_argument_bounds"] = startup_sites.get(row["source_va"])
    verdict = "crt_dynamic_initializer_array_not_validator_predicate"
    return {
        "schema_version": 1,
        "tool": "scripts/b52_debug_crt_initializer.py",
        "evidence_level": "L3",
        "pe_sha256": pe_hash,
        "crt_import_thunks": {"_initterm": initterm, "_initterm_e": initterm_e},
        "initializer_function": {
            "va": hex(INIT_FUNCTION),
            "runtime_function_range": {"start_va": hex(function_start), "end_va_exclusive": hex(function_end)},
            "call_sites": call_sites,
        },
        "debug_section": section,
        "main_initializer_array": {
            "crt_range_begin_va": hex(MAIN_BEGIN),
            "first_pointer_va": hex(MAIN_RUN_START),
            "end_exclusive_va": hex(MAIN_END),
            "leading_sentinel_or_boundary_qword_va": hex(MAIN_BEGIN),
            **main_census,
        },
        "global_crt_reference_census": global_crt_refs,
        "preinitializer_array": {
            "crt_range_begin_va": hex(PREINIT_BEGIN),
            "end_exclusive_va": hex(PREINIT_END),
            "pointer_count": preinit_count,
            "pointer_targets": [hex(value) for value in preinit_targets],
            "crt_function": "_initterm_e",
        },
        "verdict": verdict,
        "interpretation_boundary": "The on-disk .debug pointer run is passed to imported CRT _initterm, while the adjacent four-entry range is passed to _initterm_e. This identifies the run as CRT initialization callbacks, not editor validation predicates. L3 static classification only; no runtime/L4 claim.",
        "l4_status": "0; static reverse engineering only",
    }


def selftest(data: dict[str, Any]) -> list[tuple[str, bool]]:
    main = data["main_initializer_array"]
    calls = {row["import"]: row for row in data["initializer_function"]["call_sites"]}
    global_refs = data["global_crt_reference_census"]
    return [
        ("expected_pe_hash", data["pe_sha256"] == EXPECTED_PE_SHA256),
        ("crt_iat_imports", data["crt_import_thunks"]["_initterm"]["import"]["name"] == "_initterm" and data["crt_import_thunks"]["_initterm_e"]["import"]["name"] == "_initterm_e"),
        ("startup_call_bounds", calls["_initterm"]["first_argument_rcx"] == hex(MAIN_BEGIN) and calls["_initterm"]["second_argument_rdx"] == hex(MAIN_END) and calls["_initterm_e"]["first_argument_rcx"] == hex(PREINIT_BEGIN) and calls["_initterm_e"]["second_argument_rdx"] == hex(PREINIT_END)),
        ("main_initializer_762_entries", main["pointer_count"] == 762 and main["unique_target_count"] == 589),
        ("initializer_wrapper_census", main["tail_jump_wrapper_count"] == 497 and main["unique_tail_jump_destination_count"] == 490 and main["all_entries_are_pointer_values_in_rdata"]),
        ("global_direct_crt_callsite_census", global_refs["direct_reference_count"] == 2 and {row["import"] for row in global_refs["direct_call_or_jump_to_crt_thunks"]} == {"_initterm", "_initterm_e"} and global_refs["direct_references_all_owned_by_startup_function"]),
        ("global_crt_iat_reference_census", global_refs["iat_reference_count"] == 2 and {row["import"] for row in global_refs["rip_relative_call_or_jump_to_iat_slots"]} == {"_initterm", "_initterm_e"}),
        ("crt_array_verdict_not_validator", data["verdict"] == "crt_dynamic_initializer_array_not_validator_predicate"),
        ("nonexecuting_debug_section", data["debug_section"]["characteristics"] == "0x40000040" and not data["debug_section"]["executable"]),
        ("l4_zero", data["l4_status"].startswith("0;")),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Classify the .debug run by CRT initializer call chains and PE-wide direct-call census.",
                                     epilog="L3 static evidence only; the array is an initializer list, not a recovered validator set; L4=0.")
    parser.add_argument("--pe", type=Path, default=DEFAULT_PE, help="read-only editor.exe path under worktree")
    parser.add_argument("--json", nargs="?", const=str(DEFAULT_JSON), metavar="PATH", help="write evidence JSON under worktree")
    parser.add_argument("--dump", action="store_true", help="print the full evidence object")
    parser.add_argument("--selftest", action="store_true", help="verify imports, global direct-call census, bounds, array census, and L4 boundary")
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
            print(json.dumps({"verdict": data["verdict"], "main_initializer_array": data["main_initializer_array"], "preinitializer_array": data["preinitializer_array"]}, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, struct.error, pefile.PEFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
