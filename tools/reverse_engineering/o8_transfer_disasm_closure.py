#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static PE exception-table, RIP-xref and MSVC RTTI/vtable investigation for O8."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

import fm27_config as cfg
sys.path.insert(0, str(cfg.ROOT / "tools" / "game_engine" / "lib"))
from x64_static_probe import PEImage

TARGET_NAMES = {
    "create_newgens_for_club": "REGENERATION_MANAGER::create_newgens_for_club",
    "fill_newgen_spec_new_data": "REGENERATION_MANAGER_fill_newgen_spec_new_data_fm26",
    "fix_future_regen_wrong_attributes": "REGENERATION_MANAGER_fix_future_regen_wrong_attributes_fm27",
    "youth_rating": "youth_rating",
    "youth_recruitment": "youth_recruitment",
    "transfer_manager": ".?AVTRANSFER_MANAGER@@",
    "scout_manager": ".?AVSCOUT_MANAGER@@",
    "ffp_manager": ".?AVFINANCIAL_FAIR_PLAY_MANAGER@@",
    "regen_manager": ".?AVREGENERATION_MANAGER@@",
    "future_regen": ".?AVFUTURE_REGEN@db@@",
    "person_value_filter": ".?AVPERSON_VALUE_FILTER_RULE@@",
    "person_wage_filter": ".?AVPERSON_WAGE_FILTER_RULE@@",
    "ffp_sanction": ".?AVCLUB_FFP_SANCTION_INFO@db@@",
}

class PEView(PEImage):
    def data_directory(self, index: int) -> tuple[int, int]:
        o = self.optional_offset
        count = struct.unpack_from("<I", self.data, o + 108)[0]
        if index >= count:
            return 0, 0
        return struct.unpack_from("<II", self.data, o + 112 + 8 * index)

    def section_bytes(self, rva: int, size: int) -> bytes:
        off = self.rva_to_offset(rva)
        if off is None or off + size > len(self.data):
            raise ValueError(f"unmapped RVA range {rva:#x}+{size:#x}")
        return self.data[off:off + size]

    def runtime_table(self) -> tuple[list[dict[str, int]], dict[str, Any]]:
        rva, size = self.data_directory(3)  # IMAGE_DIRECTORY_ENTRY_EXCEPTION
        if not rva or size < 12:
            return [], {"directory_rva": f"0x{rva:X}", "directory_size": size, "status": "absent"}
        if size % 12:
            raise ValueError(f"exception directory size is not RUNTIME_FUNCTION multiple of 12: {size:#x}")
        rows: list[dict[str, int]] = []
        valid = invalid = 0
        for pos in range(0, size, 12):
            begin, end, unwind = struct.unpack("<III", self.section_bytes(rva + pos, 12))
            # In PE32+ x64 IMAGE_RUNTIME_FUNCTION_ENTRY: BeginAddress, EndAddress, UnwindInfoAddress (RVA).
            if begin < end <= self.size_of_image and self.section_for_rva(begin) and self.section_for_rva(end - 1):
                rows.append({"begin_rva": begin, "end_rva": end, "unwind_rva": unwind})
                valid += 1
            else:
                invalid += 1
        rows.sort(key=lambda x: (x["begin_rva"], x["end_rva"]))
        return rows, {"directory_rva": f"0x{rva:X}", "directory_size": size,
                      "entry_size": 12, "raw_entry_count": size // 12,
                      "valid_entry_count": valid, "invalid_entry_count": invalid,
                      "status": "parsed"}

def _all_strings(pe: PEView) -> list[dict[str, Any]]:
    rows = []
    for m in re.finditer(rb"[ -~]{4,}\x00", pe.data):
        raw = m.group()[:-1]
        try: text = raw.decode("ascii")
        except UnicodeDecodeError: continue
        sec = next((s for s in pe.sections if int(s["raw_offset"]) <= m.start() < int(s["raw_offset"]) + int(s["raw_size"])), None)
        if not sec: continue
        rva = int(sec["virtual_address"]) + m.start() - int(sec["raw_offset"])
        for key, needle in TARGET_NAMES.items():
            if needle.lower() in text.lower():
                rows.append({"key": key, "rva": rva, "text": text, "kind": "rtti_name" if text.startswith((".?AV", ".?AU")) else "string"})
    return rows

def _insn_rip_targets(insn: Any) -> list[int]:
    from capstone.x86_const import X86_OP_MEM, X86_REG_RIP
    return [insn.address + insn.size + int(op.mem.disp) for op in insn.operands
            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP]

def _scan_xrefs(pe: PEView, funcs: list[dict[str, int]], target_rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    target_map: dict[int, list[dict[str, Any]]] = {}
    for row in target_rows:
        target_map.setdefault(row["rva"], []).append(row)
    md = Cs(CS_ARCH_X86, CS_MODE_64); md.detail = True
    matches: list[dict[str, Any]] = []
    decoded = decode_failures = 0
    for fn in funcs:
        size = fn["end_rva"] - fn["begin_rva"]
        try: raw = pe.section_bytes(fn["begin_rva"], size)
        except ValueError:
            decode_failures += 1; continue
        try:
            for insn in md.disasm(raw, fn["begin_rva"]):
                decoded += 1
                for tgt in _insn_rip_targets(insn):
                    if tgt in target_map:
                        matches.append({"function_start_rva": f"0x{fn['begin_rva']:X}",
                            "function_end_rva": f"0x{fn['end_rva']:X}",
                            "function_start_va": f"0x{pe.image_base + fn['begin_rva']:X}",
                            "instruction_rva": f"0x{insn.address:X}", "instruction_bytes": insn.bytes.hex(),
                            "mnemonic": insn.mnemonic, "op_str": insn.op_str,
                            "target_rva": f"0x{tgt:X}",
                            "targets": [{k: v for k, v in row.items() if k != "rva"} for row in target_map[tgt]]})
        except Exception:
            decode_failures += 1
    return matches, {"functions_scanned": len(funcs), "instructions_decoded": decoded,
                     "decode_failures": decode_failures, "matched_rip_references": len(matches)}

def _decode_selected_functions(pe: PEView, funcs: list[dict[str, int]], xrefs: list[dict[str, Any]], vtables: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    from capstone.x86_const import X86_OP_IMM, X86_OP_MEM
    by_start = {f["begin_rva"]: f for f in funcs}
    starts = {int(x["function_start_rva"], 16) for x in xrefs}
    for table in vtables:
        starts.update(int(x["entry_rva"], 16) for x in table["virtual_functions"])
    md = Cs(CS_ARCH_X86, CS_MODE_64); md.detail = True
    results = []
    for start in sorted(starts):
        fn = by_start.get(start)
        if not fn: continue
        raw = pe.section_bytes(start, fn["end_rva"] - start)
        insns = []
        for insn in md.disasm(raw, start):
            immediates = [int(op.imm) for op in insn.operands if op.type == X86_OP_IMM]
            calls = [f"0x{int(op.imm):X}" for op in insn.operands if op.type == X86_OP_IMM and insn.mnemonic in ("call", "jmp")]
            memops = [{"base": insn.reg_name(op.mem.base) if op.mem.base else None,
                       "index": insn.reg_name(op.mem.index) if op.mem.index else None,
                       "scale": int(op.mem.scale), "displacement": int(op.mem.disp),
                       "operand_size": int(op.size)} for op in insn.operands if op.type == X86_OP_MEM]
            insns.append({"rva": f"0x{insn.address:X}", "bytes": insn.bytes.hex(), "mnemonic": insn.mnemonic,
                          "op_str": insn.op_str, "immediates": immediates, "memory_operands": memops,
                          "direct_targets": calls, "rip_targets": [f"0x{x:X}" for x in _insn_rip_targets(insn)]})
        results.append({"start_rva": f"0x{start:X}", "end_rva": f"0x{fn['end_rva']:X}",
                        "start_va": f"0x{pe.image_base+start:X}", "size": fn["end_rva"]-start,
                        "instructions": insns, "instruction_count": len(insns),
                        "immediate_constants": sorted({v for i in insns for v in i["immediates"]}),
                        "memory_displacements": sorted({m["displacement"] for i in insns for m in i["memory_operands"]}),
                        "direct_call_targets": sorted({t for i in insns for t in i["direct_targets"]})})
    return results

def _find_type_descriptor_rva(name_rva: int) -> int:
    # x64 MSVC TypeDescriptor has pVFTable + spare qword before decorated name.
    return name_rva - 16

def _parse_col_vtables(pe: PEView, target_rows: list[dict[str, Any]], funcs: list[dict[str, int]]) -> list[dict[str, Any]]:
    # Conservative COL/vftable recognition; require signature=1, self RVA consistency,
    # and a type-descriptor RVA exactly matching one of our named target types.
    type_names = {row["rva"]: row["text"] for row in target_rows if row["kind"] == "rtti_name"}
    if not type_names: return []
    td_rvas = {_find_type_descriptor_rva(rva): name for rva, name in type_names.items()}
    valid_func_starts = {f["begin_rva"] for f in funcs}
    cols: dict[int, tuple[str, int]] = {}
    for sec in pe.sections:
        if not (int(sec["characteristics"]) & 0x40000000): continue
        rva, size = int(sec["virtual_address"]), int(sec["raw_size"])
        raw = pe.section_bytes(rva, size)
        # COL is 24 bytes on x64: signature, offset, cdOffset, pTypeDescriptor RVA,
        # pClassDescriptor RVA, pSelf RVA.
        for off in range(0, max(0, len(raw) - 23), 4):
            sig, obj_off, cd, td, chd, selfrva = struct.unpack_from("<IIIIII", raw, off)
            colrva = rva + off
            if sig == 1 and selfrva == colrva and td in td_rvas:
                cols[colrva] = (td_rvas[td], obj_off)
    result = []
    # vftable locator pointer immediately precedes first virtual function pointer.
    for sec in pe.sections:
        if not (int(sec["characteristics"]) & 0x40000000): continue
        rva, size = int(sec["virtual_address"]), int(sec["raw_size"])
        raw = pe.section_bytes(rva, size)
        for off in range(0, max(0, len(raw) - 15), 8):
            q = struct.unpack_from("<Q", raw, off)[0]
            colrva = q - pe.image_base
            if colrva not in cols: continue
            entries = []
            for j in range(1, min(65, (len(raw) - off) // 8)):
                ptr = struct.unpack_from("<Q", raw, off + 8*j)[0]
                frva = ptr - pe.image_base
                if frva not in valid_func_starts: break
                fn = next(f for f in funcs if f["begin_rva"] == frva)
                entries.append({"slot": j-1, "entry_rva": f"0x{frva:X}", "end_rva": f"0x{fn['end_rva']:X}"})
            if entries:
                type_name, obj_off = cols[colrva]
                result.append({"type": type_name, "col_rva": f"0x{colrva:X}",
                    "vftable_rva": f"0x{rva+off+8:X}", "object_offset": obj_off,
                    "virtual_functions": entries, "recognition": "strict COL + exact function-start pointer match"})
    # duplicate recognition can happen from overlapping / repeated sections; dedupe by table RVA.
    return list({r["vftable_rva"]: r for r in result}.values())

def run(output: Path) -> dict[str, Any]:
    pe = PEView(cfg.GAME_PLUGIN_DLL)
    funcs, table_meta = pe.runtime_table()
    target_rows = _all_strings(pe)
    xrefs, scan_meta = _scan_xrefs(pe, funcs, target_rows)
    vtables = _parse_col_vtables(pe, target_rows, funcs)
    selected_disassembly = _decode_selected_functions(pe, funcs, xrefs, vtables)
    return {"format": "o8-disassembly-closure-v1", "binary": cfg.GAME_PLUGIN_DLL.name,
        "sha256": hashlib.sha256(pe.data).hexdigest(), "image_base": f"0x{pe.image_base:X}",
        "size_of_image": f"0x{pe.size_of_image:X}", "exception_directory": table_meta,
        "scan": scan_meta,
        "target_strings_and_rtti": [{**r, "rva": f"0x{r['rva']:X}", "va": f"0x{pe.image_base+r['rva']:X}"} for r in target_rows],
        "rip_xrefs": xrefs, "vftables": vtables, "selected_function_disassembly": selected_disassembly,
        "limits": ["No semantic labels are assigned from names alone.",
          "A function-like literal is a target string; only matched code xrefs establish its referencing function.",
          "Indirect references, non-RIP references and runtime-generated dispatch may be missed.",
          "No pseudocode or numerical coefficients are claimed unless supported by decoded function bodies."]}

def selftest() -> bool:
    pe = PEView(cfg.GAME_PLUGIN_DLL)
    rva, size = pe.data_directory(3)
    if not rva or size % 12: return False
    rows, meta = pe.runtime_table()
    return bool(rows) and meta["valid_entry_count"] > 0 and all(x["begin_rva"] < x["end_rva"] for x in rows)

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--output", type=Path, default=cfg.SCRATCH_DIR / "w8_deep_overnight" / "o8_transfer_ai_finance_regen" / "out" / "disasm_closure.json")
    args = ap.parse_args()
    try:
        if args.selftest:
            ok = selftest(); print("PASS: PE exception directory parsed" if ok else "FAIL: PE exception directory", file=sys.stderr if not ok else sys.stdout)
            return 0 if ok else 1
        result = run(args.output)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({"exception_directory": result["exception_directory"], "scan": result["scan"], "vftables": len(result["vftables"]), "rip_xrefs": len(result["rip_xrefs"])}))
        return 0
    except Exception as exc:
        print(f"fatal: {exc}", file=sys.stderr); return 2

if __name__ == "__main__": raise SystemExit(main())
