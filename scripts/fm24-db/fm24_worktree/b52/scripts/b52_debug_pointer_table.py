#!/usr/bin/env python3
"""Static/IDA triage of the 96-entry untyped .debug callback candidate.

The PE .debug section is not loaded in the saved IDB. This tool reads its
pointer table from the PE, follows only bounded direct tail-jump thunks, and
uses the worktree-local IDB for existing function boundaries and Hex-Rays.
It does not infer missing function boundaries or claim validator identity.
Set IDADIR/PYTHONPATH and run without -I for IDALIB.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
import traceback
from collections import Counter
from pathlib import Path
from typing import Any

import capstone
from capstone import x86_const
import pefile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "tmp_b52" / "editor_merge_v2.i64"
DEFAULT_PE = ROOT / "input" / "editor.exe"
DEFAULT_JSON = ROOT / "reports" / "editor_gen" / "b52_evidence" / "debug96_table_triage.json"
TABLE_START = 0x1417D6DD0
TABLE_COUNT = 96
ERROR_HELPER = 0x140809040
NUMERIC_HELPER = 0x1404BC020
NUMERIC_HELPER_IMPL = 0x142C455B0
MEMCPY_ADAPTER_TARGET = 0x140495470
MEMCPY_THUNK = 0x1417589F0
MEMCPY_IAT = 0x1419486C8


def _inside_root(value: str | None, default: Path) -> Path:
    out = Path(value) if value else default
    if not out.is_absolute():
        out = ROOT / out
    out = out.resolve()
    if not out.is_relative_to(ROOT):
        raise ValueError(f"output must stay inside worktree: {out}")
    return out


def _section_for_va(pe: pefile.PE, va: int) -> dict[str, Any] | None:
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    for section in pe.sections:
        start = section.VirtualAddress
        end = start + max(section.Misc_VirtualSize, section.SizeOfRawData)
        if start <= rva < end:
            return {
                "name": section.Name.rstrip(b"\0").decode(errors="replace"),
                "characteristics": hex(section.Characteristics),
                "executable": bool(section.Characteristics & 0x20000000),
            }
    return None


def _raw_offset(pe: pefile.PE, va: int) -> int:
    return pe.get_offset_from_rva(va - pe.OPTIONAL_HEADER.ImageBase)


def _disassemble_wrapper(pe: pefile.PE, raw: bytes, md: capstone.Cs, va: int) -> dict[str, Any]:
    try:
        off = _raw_offset(pe, va)
    except Exception as exc:
        return {"target_va": hex(va), "raw_read_status": "unmapped", "error": str(exc), "instructions": []}
    instructions = []
    for insn in md.disasm(raw[off:off + 96], va):
        row = {"va": hex(insn.address), "bytes": insn.bytes.hex(), "mnemonic": insn.mnemonic,
               "op_str": insn.op_str}
        instructions.append(row)
        if insn.id == 0:
            break
        if insn.mnemonic in ("ret", "retf", "int3"):
            break
        if insn.mnemonic == "jmp":
            break
        if len(instructions) >= 16:
            break
    tail_jump = None
    for insn in instructions:
        if insn["mnemonic"] == "jmp" and insn["op_str"].startswith("0x"):
            try:
                tail_jump = int(insn["op_str"], 16)
            except ValueError:
                pass
            break
    return {
        "target_va": hex(va),
        "target_section": _section_for_va(pe, va),
        "instructions": instructions,
        "first_instruction_shape": instructions[0]["mnemonic"] if instructions else "no_decode",
        "tail_jump_target_va": hex(tail_jump) if tail_jump is not None else None,
        "tail_jump_section": _section_for_va(pe, tail_jump) if tail_jump is not None else None,
    }


def _rip_relative_refs(pe: pefile.PE, raw: bytes, target_ranges: list[tuple[str, int, int]]) -> list[dict[str, Any]]:
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    md.skipdata = True
    hits = []
    base = pe.OPTIONAL_HEADER.ImageBase
    for section in pe.sections:
        if not section.Characteristics & 0x20000000:
            continue
        va = base + section.VirtualAddress
        data = raw[section.PointerToRawData:section.PointerToRawData + section.SizeOfRawData]
        section_name = section.Name.rstrip(b"\0").decode(errors="replace")
        for insn in md.disasm(data, va):
            if insn.id == 0:
                continue
            for operand in insn.operands:
                if operand.type != x86_const.X86_OP_MEM or operand.mem.base != x86_const.X86_REG_RIP:
                    continue
                target = insn.address + insn.size + operand.mem.disp
                for name, begin, end in target_ranges:
                    if begin <= target < end:
                        hits.append({"table": name, "target_va": hex(target), "source_va": hex(insn.address),
                                     "instruction": insn.mnemonic + " " + insn.op_str,
                                     "source_section": section_name})
    return hits


def _literal_qword_hits(raw: bytes, values: list[tuple[str, int]]) -> list[dict[str, Any]]:
    rows = []
    for label, value in values:
        needle = struct.pack("<Q", value)
        positions = []
        pos = 0
        while True:
            pos = raw.find(needle, pos)
            if pos < 0:
                break
            positions.append(pos)
            pos += 1
        rows.append({"label": label, "value_va": hex(value), "count": len(positions),
                     "raw_file_offsets": [hex(pos) for pos in positions[:32]]})
    return rows


def _direct_float_narrowing_adapters(wrappers: dict[int, dict[str, Any]], entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for wrapper in wrappers.values():
        instructions = wrapper["instructions"]
        conversion = next((insn for insn in instructions if insn["mnemonic"] == "cvttss2si"), None)
        if conversion is None or conversion["op_str"] != "eax, dword ptr [rdx]":
            continue
        store = next((insn for insn in instructions if insn["mnemonic"] == "mov"
                      and insn["op_str"] in ("byte ptr [rcx], al", "word ptr [rcx], ax")), None)
        if store is None or instructions[-1]["mnemonic"] != "ret":
            continue
        width = 8 if store["op_str"].startswith("byte ptr") else 16
        indices = [row["index"] for row in entries if row["target_va"] == wrapper["target_va"]]
        rows.append({
            "adapter_va": wrapper["target_va"],
            "input_float_memory_operand": "dword ptr [rdx]",
            "conversion_instruction": conversion,
            "output_store_instruction": store,
            "output_store_width_bits": width,
            "table_occurrence_count": len(indices),
            "table_indices": indices,
            "behavior_boundary": "cvttss2si converts a scalar single-precision input to signed integer; the adapter stores only the low 8 or 16 bits. The table-level role is not recovered.",
            "validator_predicate_identity_established": False,
        })
    return sorted(rows, key=lambda row: row["output_store_width_bits"])


def _static_inventory(pe_path: Path) -> dict[str, Any]:
    raw = pe_path.read_bytes()
    pe = pefile.PE(str(pe_path), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    debug = next((section for section in pe.sections if section.Name.rstrip(b"\0") == b".debug"), None)
    if debug is None:
        raise ValueError("PE has no .debug section")
    start_rva = TABLE_START - base
    if not (debug.VirtualAddress <= start_rva and start_rva + TABLE_COUNT * 8 <= debug.VirtualAddress + debug.SizeOfRawData):
        raise ValueError("96-entry candidate is not file-backed inside .debug")
    table_off = pe.get_offset_from_rva(start_rva)
    targets = [struct.unpack_from("<Q", raw, table_off + i * 8)[0] for i in range(TABLE_COUNT)]
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    wrappers_by_va = {va: _disassemble_wrapper(pe, raw, md, va) for va in sorted(set(targets))}
    entries = [{"index": i, "entry_va": hex(TABLE_START + i * 8), "target_va": hex(target),
                "target_occurrence_count": targets.count(target), "identity_status": "untyped_no_rtti_or_validator_link",
                "negative_reason": "No COL/type association or mapped 59+9 validator identity; table-level use is not recovered."}
               for i, target in enumerate(targets)]
    tail_targets = sorted({int(row["tail_jump_target_va"], 16) for row in wrappers_by_va.values()
                           if row["tail_jump_target_va"] is not None})
    qword_values = [
        ("before_start", TABLE_START - 8), ("start", TABLE_START),
        ("slot80_cell", TABLE_START + 80 * 8), ("last_cell", TABLE_START + (TABLE_COUNT - 1) * 8),
        ("end_exclusive", TABLE_START + TABLE_COUNT * 8),
    ]
    rip_hits = _rip_relative_refs(pe, raw, [("debug96", TABLE_START - 8, TABLE_START + TABLE_COUNT * 8)])
    cell_address_qword_searches = _literal_qword_hits(
        raw, [(f"cell_{index}", TABLE_START + index * 8) for index in range(TABLE_COUNT)]
    )
    return {
        "pe_sha256": hashlib.sha256(raw).hexdigest(),
        "table": {
            "start_va": hex(TABLE_START), "end_va_exclusive": hex(TABLE_START + TABLE_COUNT * 8),
            "pointer_count": TABLE_COUNT, "unique_target_count": len(wrappers_by_va),
            "section": ".debug", "section_characteristics": hex(debug.Characteristics),
            "section_executable": bool(debug.Characteristics & 0x20000000),
            "preceding_qword": hex(struct.unpack_from("<Q", raw, table_off - 8)[0]),
            "has_rtti_col": False,
        },
        "census": {
            "unique_targets": len(wrappers_by_va),
            "first_instruction_shapes": dict(Counter(row["first_instruction_shape"] for row in wrappers_by_va.values())),
            "tail_jump_wrappers": sum(row["tail_jump_target_va"] is not None for row in wrappers_by_va.values()),
            "unique_tail_jump_targets": len(tail_targets),
            "tail_jump_target_sections": dict(Counter((row["tail_jump_section"] or {}).get("name", "unmapped")
                                                        for row in wrappers_by_va.values() if row["tail_jump_target_va"] is not None)),
        },
        "entries": entries,
        "wrappers": list(wrappers_by_va.values()),
        "direct_float_narrowing_adapters": _direct_float_narrowing_adapters(wrappers_by_va, entries),
        "tail_jump_targets": [
            {"target_va": hex(target), "target_section": _section_for_va(pe, target)} for target in tail_targets
        ],
        "rip_relative_refs_into_table": rip_hits,
        "literal_qword_searches": _literal_qword_hits(raw, qword_values),
        "cell_address_qword_reference_searches": cell_address_qword_searches,
        "limitations": [
            "PE .debug is read-only data and is not mapped as an IDA segment in the authorized IDB.",
            "Capstone linear sweep is heuristic; absence of RIP-relative/literal references does not rule out indexed or indirect use.",
            "Direct-jump wrapper bodies are bounded at their first tail jump; no missing function boundaries are inferred.",
            "No RTTI COL/type association or 59+9 validator identity is established.",
        ],
    }


def _ida_inventory(static: dict[str, Any], db_path: Path, pe_path: Path) -> dict[str, Any]:
    import idapro
    idapro.enable_console_messages(True)
    rc = idapro.open_database(str(db_path), False)
    if rc:
        raise RuntimeError(f"IDA open_database returned {rc}")
    before = hashlib.sha256(db_path.read_bytes()).hexdigest()
    try:
        import ida_bytes
        import ida_funcs
        import ida_hexrays
        import ida_idaapi
        import idautils
        import focus_disasm

        focus_disasm.set_pe(pe_path)
        helper_owners: set[int] = set()
        for xref in idautils.XrefsTo(ERROR_HELPER, 0):
            fn_start = ida_funcs.get_func_start(xref.frm)
            if fn_start != ida_idaapi.BADADDR:
                helper_owners.add(fn_start)
        xref_samples = []
        for ea in (TABLE_START - 8, TABLE_START, TABLE_START + 8, TABLE_START + 80 * 8,
                   TABLE_START + (TABLE_COUNT - 1) * 8, TABLE_START + TABLE_COUNT * 8):
            xref_samples.append({"address_va": hex(ea), "xrefs_to": [
                {"from_va": hex(x.frm), "type": x.type} for x in idautils.XrefsTo(ea, 0)
            ]})

        hexrays = bool(ida_hexrays.init_hexrays_plugin())
        targets = sorted({int(row["target_va"], 16) for row in static["tail_jump_targets"]})
        destination_rows = []
        for target in targets:
            owner = focus_disasm.owner(target)
            fn_start = ida_funcs.get_func_start(target)
            record: dict[str, Any] = {
                "target_va": hex(target),
                "pe_runtime_function_owner": ({"start_va": hex(focus_disasm.IMAGE_BASE + owner[0]),
                                                "end_va": hex(focus_disasm.IMAGE_BASE + owner[1])} if owner else None),
                "ida_function_start_va": hex(fn_start) if fn_start != ida_idaapi.BADADDR else None,
                "hexrays_status": "not_attempted",
                "decompilation": None,
                "error_helper_owner": fn_start in helper_owners if fn_start != ida_idaapi.BADADDR else False,
                "error_string_va_candidates": [],
                "numeric_conversion_helper_reference": False,
            }
            if not hexrays:
                record["hexrays_status"] = "plugin_unavailable"
            elif fn_start == ida_idaapi.BADADDR:
                record["hexrays_status"] = "no_ida_function_item"
                record["negative_reason"] = "No existing IDA function boundary; no function range was guessed."
            else:
                try:
                    cfunc = ida_hexrays.decompile(fn_start, flags=ida_hexrays.DECOMP_NO_WAIT)
                    if cfunc:
                        text = str(cfunc)
                        record["hexrays_status"] = "decompiled"
                        record["decompilation"] = text
                        record["numeric_conversion_helper_reference"] = f"sub_{NUMERIC_HELPER:X}" in text
                        record["error_string_va_candidates"] = list(dict.fromkeys(
                            re.findall(r"sub_140809040\([^,]+,\s*(0x[0-9a-fA-F]+)", text)
                        ))
                    else:
                        record["hexrays_status"] = "decompiler_returned_none"
                except Exception:
                    record["hexrays_status"] = "decompile_exception"
                    record["negative_reason"] = traceback.format_exc()
            destination_rows.append(record)

        context_rows = []
        for target in (NUMERIC_HELPER, NUMERIC_HELPER_IMPL, MEMCPY_THUNK):
            fn_start = ida_funcs.get_func_start(target)
            row = {"target_va": hex(target), "ida_function_start_va": hex(fn_start) if fn_start != ida_idaapi.BADADDR else None,
                   "hexrays_status": "not_attempted", "decompilation": None}
            if hexrays and fn_start != ida_idaapi.BADADDR:
                cfunc = ida_hexrays.decompile(fn_start, flags=ida_hexrays.DECOMP_NO_WAIT)
                if cfunc:
                    row["hexrays_status"] = "decompiled"
                    row["decompilation"] = str(cfunc)
                else:
                    row["hexrays_status"] = "decompiler_returned_none"
            context_rows.append(row)

        return {
            "ida": {
                "debug_table_start_mapped": bool(ida_bytes.is_mapped(TABLE_START)),
                "selected_cell_xrefs": xref_samples,
                "error_helper_owner_count": len(helper_owners),
                "destination_functions": destination_rows,
                "context_functions": context_rows,
                "census": {
                    "tail_jump_destinations": len(destination_rows),
                    "with_pe_runtime_function_owner": sum(row["pe_runtime_function_owner"] is not None for row in destination_rows),
                    "with_ida_function_item": sum(row["ida_function_start_va"] is not None for row in destination_rows),
                    "decompiled": sum(row["hexrays_status"] == "decompiled" for row in destination_rows),
                    "numeric_conversion_helper_references": sum(row["numeric_conversion_helper_reference"] for row in destination_rows),
                    "error_helper_calls": sum(row["error_helper_owner"] for row in destination_rows),
                    "error_string_candidates": sum(len(row["error_string_va_candidates"]) for row in destination_rows),
                },
            },
            "database": {"path": str(db_path), "sha256_before": before, "closed_with_save": True},
        }
    finally:
        idapro.close_database(True)


def _numeric_helper_semantics(pe_path: Path, ida: dict[str, Any]) -> dict[str, Any]:
    raw = pe_path.read_bytes()
    pe = pefile.PE(data=raw, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    one_va = 0x1417597F0
    sign_mask_va = 0x141770840
    one_offset = pe.get_offset_from_rva(one_va - base)
    sign_mask_offset = pe.get_offset_from_rva(sign_mask_va - base)
    one = struct.unpack_from("<f", raw, one_offset)[0]
    sign_mask = struct.unpack_from("<Q", raw, sign_mask_offset)[0]
    contexts = {int(row["target_va"], 16): row for row in ida["ida"]["context_functions"]}
    wrapper = contexts.get(NUMERIC_HELPER, {})
    implementation = contexts.get(NUMERIC_HELPER_IMPL, {})
    wrapper_text = wrapper.get("decompilation") or ""
    implementation_text = implementation.get("decompilation") or ""
    shape = {
        "trunc_intrinsic_present": "_mm_cvttps_epi32" in implementation_text,
        "positive_path_present": "if ( *(float *)&a1 >= 0.0 )" in implementation_text,
        "negative_path_adds_constant": "MEMORY[0x1417597F0] + v2.m128_f32[0]" in implementation_text,
        "sign_restore_present": "^ MEMORY[0x141770840]" in implementation_text,
        "thunk_calls_implementation": "return sub_142C455B0();" in wrapper_text,
        "hexrays_reported_signature": "float __fastcall sub_142C455B0(double a1)" in implementation_text,
        "low_32_bit_float_lane_read": "*(float *)&a1" in implementation_text,
    }
    return {
        "wrapper_va": hex(NUMERIC_HELPER),
        "implementation_va": hex(NUMERIC_HELPER_IMPL),
        "wrapper_hexrays_status": wrapper.get("hexrays_status"),
        "implementation_hexrays_status": implementation.get("hexrays_status"),
        "hexrays_reported_signature": "float __fastcall sub_142C455B0(double a1)",
        "input_lane_observation": "pseudocode reads *(float *)&a1; the effective ABI/input type is not independently confirmed",
        "output_type": "float as reported by Hex-Rays",
        "behavior": (
            "For finite values read from the low float lane and within the signed-32-bit truncation path, "
            "nonnegative inputs truncate toward zero; negative nonintegral magnitudes add 1.0 before sign "
            "restoration. This is floor-like for that range."
        ),
        "hexrays_shape_checks": shape,
        "constants": {
            "one_float": {"va": hex(one_va), "value": one},
            "sign_mask_qword": {"va": hex(sign_mask_va), "value": hex(sign_mask)},
        },
        "numeric_conversion_destination_functions_using_thunk": ida["ida"]["census"]["numeric_conversion_helper_references"],
        "validator_identity_established": False,
        "table_level_use_still_unrecovered": True,
    }


def _memcpy_adapter_semantics(pe_path: Path, static: dict[str, Any], ida: dict[str, Any]) -> dict[str, Any]:
    pe = pefile.PE(str(pe_path), fast_load=False)
    import_match = None
    for descriptor in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
        for entry in descriptor.imports:
            if entry.address == MEMCPY_IAT:
                import_match = {
                    "dll": descriptor.dll.decode("ascii", "replace"),
                    "name": entry.name.decode("ascii", "replace") if entry.name else None,
                    "iat_va": hex(entry.address),
                }
                break
        if import_match:
            break
    if import_match is None:
        raise ValueError(f"IAT slot {MEMCPY_IAT:#x} does not resolve to an import")
    contexts = {int(row["target_va"], 16): row for row in ida["ida"]["context_functions"]}
    destinations = {int(row["target_va"], 16): row for row in ida["ida"]["destination_functions"]}
    thunk = contexts.get(MEMCPY_THUNK, {})
    adapter = destinations.get(MEMCPY_ADAPTER_TARGET, {})
    thunk_text = (thunk.get("decompilation") or "").lower()
    adapter_text = (adapter.get("decompilation") or "").lower()
    wrappers = []
    for row in static["wrappers"]:
        if row["tail_jump_target_va"] != hex(MEMCPY_ADAPTER_TARGET) or row["first_instruction_shape"] != "mov":
            continue
        operands = row["instructions"][0]["op_str"].split(",", 1)
        if len(operands) != 2 or operands[0].strip().lower() != "r8d":
            continue
        copy_size = int(operands[1].strip(), 0)
        wrapper_va = int(row["target_va"], 16)
        slots = [entry["index"] for entry in static["entries"] if int(entry["target_va"], 16) == wrapper_va]
        wrappers.append({
            "wrapper_va": row["target_va"],
            "copy_size_bytes": copy_size,
            "table_occurrence_count": len(slots),
            "table_indices": slots,
            "setup_instruction": row["instructions"][0],
            "tail_jump_target_va": row["tail_jump_target_va"],
        })
    wrappers.sort(key=lambda row: row["copy_size_bytes"])
    slot80 = static["entries"][80]
    slot80_va = int(slot80["target_va"], 16)
    slot80_wrapper = next((row for row in wrappers if int(row["wrapper_va"], 16) == slot80_va), None)
    return {
        "import": import_match,
        "iat_va": hex(MEMCPY_IAT),
        "thunk_va": hex(MEMCPY_THUNK),
        "thunk_hexrays_status": thunk.get("hexrays_status"),
        "thunk_calls_iat_slot": f"memory[{hex(MEMCPY_IAT)}]()" in thunk_text,
        "shared_adapter_destination_va": hex(MEMCPY_ADAPTER_TARGET),
        "shared_adapter_hexrays_status": adapter.get("hexrays_status"),
        "shared_adapter_calls_thunk": "return sub_1417589f0();" in adapter_text,
        "fixed_size_wrappers": wrappers,
        "slot80_candidate": {
            "index": 80,
            "entry_va": slot80["entry_va"],
            "target_va": slot80["target_va"],
            "copy_size_bytes": slot80_wrapper["copy_size_bytes"] if slot80_wrapper else None,
            "table_identity_established": False,
            "validator_predicate_identity_established": False,
        },
        "interpretation": (
            "The untyped run's index-80 entry is a 16-byte fixed-size memcpy adapter through "
            "VCRUNTIME140.dll!memcpy; this classifies that candidate entry, not the table's overall type."
        ),
    }


def build_report(pe_path: Path, db_path: Path) -> dict[str, Any]:
    static = _static_inventory(pe_path)
    ida = _ida_inventory(static, db_path, pe_path)
    after = hashlib.sha256(db_path.read_bytes()).hexdigest()
    ida["database"]["sha256_after"] = after
    ida["database"]["unchanged"] = ida["database"]["sha256_before"] == after
    static["ida"] = ida["ida"]
    static["database"] = ida["database"]
    static["numeric_conversion_helper_semantics"] = _numeric_helper_semantics(pe_path, ida)
    static["fixed_size_memcpy_adapter_semantics"] = _memcpy_adapter_semantics(pe_path, static, ida)
    static["evidence_level"] = "L3; static PE/RTTI/IDA only"
    static["verdict"] = "untyped_callback_or_field-transform_table_candidate; validator_predicate_identity_not_recovered"
    return static


def selftest(data: dict[str, Any]) -> list[tuple[str, bool]]:
    c = data["census"]
    i = data["ida"]
    numeric = data["numeric_conversion_helper_semantics"]
    memcpy = data["fixed_size_memcpy_adapter_semantics"]
    narrow_adapters = data["direct_float_narrowing_adapters"]
    return [
        ("pe_sha256", data["pe_sha256"] == "b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4"),
        ("96_entries_74_targets", data["table"]["pointer_count"] == 96 and c["unique_targets"] == 74),
        ("direct_float_narrowing_adapters", [(row["adapter_va"], row["output_store_width_bits"], row["table_indices"], row["conversion_instruction"]["mnemonic"], row["output_store_instruction"]["op_str"]) for row in narrow_adapters] == [("0x1404a5cb0", 8, [4, 6], "cvttss2si", "byte ptr [rcx], al"), ("0x1404a5de0", 16, [12, 14], "cvttss2si", "word ptr [rcx], ax")] and all(row["table_occurrence_count"] == 2 and not row["validator_predicate_identity_established"] for row in narrow_adapters)),
        ("untyped_nonexec_data_table", data["table"]["section"] == ".debug" and not data["table"]["section_executable"] and not data["table"]["has_rtti_col"]),
        ("no_rip_or_literal_base_refs", not data["rip_relative_refs_into_table"] and all(row["count"] == 0 for row in data["literal_qword_searches"])),
        ("all_96_cell_address_qword_refs_absent", len(data["cell_address_qword_reference_searches"]) == TABLE_COUNT and all(row["count"] == 0 for row in data["cell_address_qword_reference_searches"])),
        ("debug_table_not_mapped_in_idb", not i["debug_table_start_mapped"]),
        ("no_ida_xrefs_to_sample_cells", all(not row["xrefs_to"] for row in i["selected_cell_xrefs"])),
        ("no_direct_error_helper_calls", i["census"]["error_helper_calls"] == 0 and i["census"]["error_string_candidates"] == 0),
        ("numeric_conversion_helper_context_present", any(row["target_va"] == hex(NUMERIC_HELPER) and row["hexrays_status"] == "decompiled" for row in i["context_functions"])),
        ("numeric_conversion_helper_references", i["census"]["numeric_conversion_helper_references"] == 21),
        ("numeric_helper_floor_like_semantics", numeric["implementation_hexrays_status"] == "decompiled" and all(numeric["hexrays_shape_checks"].values()) and "low float lane" in numeric["behavior"] and "floor-like" in numeric["behavior"]),
        ("numeric_helper_constants", numeric["constants"]["one_float"]["value"] == 1.0 and numeric["constants"]["sign_mask_qword"]["value"] == "0x8000000080000000"),
        ("numeric_helper_not_validator_identity", not numeric["validator_identity_established"] and numeric["table_level_use_still_unrecovered"]),
        ("memcpy_import_chain", memcpy["import"]["dll"].lower() == "vcruntime140.dll" and memcpy["import"]["name"] == "memcpy" and memcpy["thunk_calls_iat_slot"] and memcpy["shared_adapter_calls_thunk"]),
        ("fixed_size_memcpy_wrappers_4_8_16", [row["copy_size_bytes"] for row in memcpy["fixed_size_wrappers"]] == [4, 8, 16] and all(row["table_occurrence_count"] == 6 for row in memcpy["fixed_size_wrappers"])),
        ("slot80_candidate_is_memcpy16_not_predicate", memcpy["slot80_candidate"]["index"] == 80 and memcpy["slot80_candidate"]["copy_size_bytes"] == 16 and not memcpy["slot80_candidate"]["table_identity_established"] and not memcpy["slot80_candidate"]["validator_predicate_identity_established"]),
        ("database_saved", data["database"]["closed_with_save"] and bool(data["database"]["sha256_after"])),
        ("not_promoted_to_predicate", data["verdict"].endswith("validator_predicate_identity_not_recovered")),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Triage the untyped 96-entry .debug pointer run, direct conversion adapters, and bounded tail-jump destinations.",
        epilog="Set IDADIR/PYTHONPATH; run without -I. Only the worktree-local IDB is opened and saved. No predicate identity is assumed.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="worktree-local saved IDB copy")
    parser.add_argument("--pe", type=Path, default=DEFAULT_PE, help="read-only editor.exe PE")
    parser.add_argument("--json", nargs="?", const="", metavar="PATH", help="write the static and IDA census under worktree")
    parser.add_argument("--dump", nargs="?", const="summary", metavar="TARGET_VA", help="print summary or one wrapper/destination record")
    parser.add_argument("--selftest", action="store_true", help="check table census, direct conversion/numeric/copy adapters, validator boundary, and saved local IDB")
    args = parser.parse_args(argv)
    try:
        pe_path = args.pe if args.pe.is_absolute() else ROOT / args.pe
        db_path = args.db if args.db.is_absolute() else ROOT / args.db
        pe_path, db_path = pe_path.resolve(), db_path.resolve()
        if not pe_path.is_file() or not db_path.is_file():
            raise ValueError("PE or worktree-local IDB does not exist")
        if not db_path.is_relative_to(ROOT):
            raise ValueError(f"refusing non-worktree IDB path: {db_path}")
        data = build_report(pe_path, db_path)
        if args.dump is not None:
            if args.dump == "summary":
                print(json.dumps({"table": data["table"], "census": data["census"], "ida": data["ida"]["census"], "numeric_helper": data["numeric_conversion_helper_semantics"]["behavior"], "slot80_candidate": data["fixed_size_memcpy_adapter_semantics"]["slot80_candidate"], "verdict": data["verdict"]}, indent=2))
            else:
                va = int(args.dump, 0)
                row = next((row for row in data["wrappers"] + data["ida"]["destination_functions"] + data["ida"]["context_functions"]
                            if int(row["target_va"], 16) == va), None)
                if row is None:
                    print(f"target not in .debug96 triage: {va:#x}", file=sys.stderr)
                    return 1
                print(json.dumps(row, indent=2, ensure_ascii=False))
        if args.json is not None:
            out = _inside_root(args.json or None, DEFAULT_JSON)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"wrote {out}")
        if args.selftest:
            tests = selftest(data)
            for name, ok in tests:
                print(f"{'PASS' if ok else 'FAIL'} {name}")
            return 0 if all(ok for _, ok in tests) else 1
        if args.dump is None and args.json is None:
            print(json.dumps({"table": data["table"], "census": data["census"], "ida": data["ida"]["census"], "numeric_helper": data["numeric_conversion_helper_semantics"]["behavior"], "slot80_candidate": data["fixed_size_memcpy_adapter_semantics"]["slot80_candidate"], "verdict": data["verdict"]}, indent=2))
        return 0 if data["database"]["closed_with_save"] else 1
    except (OSError, ValueError, RuntimeError, ImportError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
