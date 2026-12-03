#!/usr/bin/env python3
"""Offline PE exception-table and RIP-relative xref triage for O7.

The target DLL is opened read-only. Results distinguish string xrefs from
proof that a candidate function consumes a resource.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import mmap
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fm27_config as cfg
import capstone
from capstone.x86 import X86_OP_MEM, X86_OP_IMM, X86_REG_RIP
import pefile

OUT = cfg.SCRATCH_DIR / "w8_deep_overnight" / "o7_match_engine_xg_rating" / "out"
IMAGE_EXCEPTION = pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]

# Exact string RVAs supplied by the prior literal scan; they are verified
# against the target bytes below. The pool span also catches adjacent keys.
TARGETS = {
    0x04F25698: "momentum_weightings_data",
    0x050D0F78: "oop_pitch_proximity_scores",
    0x050D0F93: "oop_attributes_scoring",
    0x050862E0: "player_ratings_data",
    0x05086348: "expected_score_data",
    0x05085D36: "normalised_distance_to_closest_occluding_player",
    0x05085D66: "normalised_players_between_shot_and_goal",
    0x05085D8F: "transformed_angle_from_shot_location_to_centre_of_goal",
    0x05085DC6: "transformed_angle_from_player_facing_to_centre_of_goal",
}
POOL = (0x05085C00, 0x05086500)


def raw_offset(sections, rva):
    for s in sections:
        if s["va"] <= rva < s["va"] + s["raw_size"]:
            return s["raw"] + rva - s["va"]
    return None


def section_for(sections, rva):
    for s in sections:
        if s["va"] <= rva < s["va"] + max(s["raw_size"], s["virtual_size"]):
            return s
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--max-func-bytes", type=int, default=1_000_000,
                    help="reject corrupt/unreasonably large exception ranges (default 1,000,000)")
    args = ap.parse_args()
    try:
        path = cfg.GAME_PLUGIN_DLL
        pe = pefile.PE(str(path), fast_load=True)
        pe.parse_data_directories(directories=[IMAGE_EXCEPTION])
        image_base = pe.OPTIONAL_HEADER.ImageBase
        sections = [{"name": s.Name.rstrip(b"\0").decode("ascii", "replace"),
                     "va": s.VirtualAddress, "virtual_size": s.Misc_VirtualSize,
                     "raw": s.PointerToRawData, "raw_size": s.SizeOfRawData,
                     "characteristics": s.Characteristics}
                    for s in pe.sections]
        if not getattr(pe, "DIRECTORY_ENTRY_EXCEPTION", None):
            raise RuntimeError("PE exception directory has no parsed RUNTIME_FUNCTION records")
        funcs = []
        section_counts = Counter()
        total_code_bytes = 0
        for row in pe.DIRECTORY_ENTRY_EXCEPTION:
            begin, end, unwind = row.struct.BeginAddress, row.struct.EndAddress, row.struct.UnwindData
            sec = section_for(sections, begin)
            funcs.append((begin, end, unwind))
            section_counts[sec["name"] if sec else "unmapped"] += 1
            total_code_bytes += max(0, end - begin)
        funcs.sort()
        records = [{"begin_rva": b, "end_rva": e, "unwind_rva": u} for b, e, u in funcs]
        strings = {}
        with path.open("rb") as f:
            with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                digest = hashlib.sha256(mm).hexdigest()
                for rva, label in TARGETS.items():
                    off = raw_offset(sections, rva)
                    if off is None or mm[off:off + len(label)] != label.encode("ascii"):
                        raise ValueError(f"target literal mismatch at RVA {rva:#x}: {label}")
                    strings[rva] = {"name": label, "file_offset": off}

                # Distinguish actual NUL-terminated ASCII keys from jump tables
                # that happen to occupy the broader .rodata pool interval.
                pool_sec = section_for(sections, POOL[0])
                pool_file = raw_offset(sections, POOL[0])
                pool_size = POOL[1] - POOL[0]
                pool_bytes = mm[pool_file:pool_file + pool_size]
                string_starts = {}
                pos = 0
                while pos < len(pool_bytes):
                    endpos = pool_bytes.find(b"\\0", pos)
                    if endpos < 0: break
                    rawstr = pool_bytes[pos:endpos]
                    if len(rawstr) >= 4 and all(0x20 <= b < 0x7f for b in rawstr):
                        string_starts[POOL[0] + pos] = rawstr.decode("ascii")
                    pos = endpos + 1

                md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
                md.detail = True
                md.skipdata = True
                xrefs = []
                candidate_functions = {}
                per_function_calls = defaultdict(set)
                for begin, end, unwind in funcs:
                    sec = section_for(sections, begin)
                    if not sec or not (sec["characteristics"] & 0x20000000):
                        continue
                    size = end - begin
                    if size <= 0 or size > args.max_func_bytes:
                        continue
                    off = raw_offset(sections, begin)
                    if off is None or off + size > len(mm):
                        continue
                    blob = mm[off:off + size]
                    for ins in md.disasm(blob, begin):
                        is_mov_lea = ins.mnemonic.lower() in ("lea", "mov", "movzx", "movsxd")
                        if is_mov_lea:
                            for op in ins.operands:
                                if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                                    dst = ins.address + ins.size + op.mem.disp
                                    label = TARGETS.get(dst)
                                    in_pool = POOL[0] <= dst < POOL[1]
                                    pool_string = string_starts.get(dst)
                                    if label or pool_string:
                                        item = {"function_start_rva": begin, "function_end_rva": end,
                                                "instruction_rva": ins.address, "target_rva": dst,
                                                "target_name": label or pool_string, "target_in_pool": in_pool,
                                                "target_is_string_start": bool(label or pool_string),
                                                "instruction": ins.mnemonic + " " + ins.op_str,
                                                "bytes": ins.bytes.hex()}
                                        xrefs.append(item)
                                        candidate_functions[begin] = (end, unwind)
                        if ins.mnemonic.lower() == "call" and ins.operands and ins.operands[0].type == X86_OP_IMM:
                            per_function_calls[begin].add(ins.operands[0].imm & 0xFFFFFFFFFFFFFFFF)

                # Retain two explicitly exploratory routines: one contains a
                # weighted-vector + exponential-looking numeric path, the other
                # has a direct call to it. This does not prove an xG linkage.
                candidate_reasons = {rva: "direct RIP-relative reference to verified string key"
                                     for rva in candidate_functions}
                for probe_rva, reason in ((0x16B30, "exploratory numeric routine; weighted sum and exp-like path, domain unproven"),
                                          (0x14AC0, "direct caller of exploratory routine 0x16B30; domain unproven")):
                    match = next(((e, u) for b, e, u in funcs if b == probe_rva), None)
                    if match:
                        candidate_functions[probe_rva] = match
                        candidate_reasons[probe_rva] = reason

                # Decode selected functions again to collect complete disassembly.
                function_details = []
                for begin, (end, unwind) in sorted(candidate_functions.items()):
                    sec = section_for(sections, begin)
                    off = raw_offset(sections, begin)
                    size = end - begin
                    insns = list(md.disasm(mm[off:off + size], begin)) if off is not None else []
                    rip_refs = []
                    for i in insns:
                        for op in i.operands:
                            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                                target = i.address + i.size + op.mem.disp
                                target_off = raw_offset(sections, target)
                                item = {"instruction_rva": i.address, "target_rva": target,
                                        "section": (section_for(sections, target) or {}).get("name"),
                                        "mnemonic": i.mnemonic, "op_str": i.op_str}
                                mnem = i.mnemonic.lower()
                                width = 8 if "sd" in mnem else 4 if "ss" in mnem else 0
                                if width and target_off is not None and target_off + width <= len(mm):
                                    rawval = mm[target_off:target_off + width]
                                    item["scalar_bytes"] = rawval.hex()
                                    item["scalar_type"] = "f64le" if width == 8 else "f32le"
                                    item["scalar_value"] = struct.unpack("<d" if width == 8 else "<f", rawval)[0]
                                rip_refs.append(item)
                    function_details.append({"begin_rva": begin, "end_rva": end, "unwind_rva": unwind,
                                             "selection_reason": candidate_reasons.get(begin), "size": size,
                                             "callees_rva": sorted(t for t in per_function_calls.get(begin, set()) if t < 0x20000000),
                                             "rip_references_in_function": rip_refs,
                                             "instructions": [{"rva": i.address, "bytes": i.bytes.hex(),
                                                               "mnemonic": i.mnemonic, "op_str": i.op_str}
                                                              for i in insns]})

                candidate_starts = set(candidate_functions)
                callers = defaultdict(set)
                # Callers are checked in all runtime functions; use the fast
                # disasm_lite API and retain only calls to xref-containing functions.
                lite = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
                lite.skipdata = True
                for begin, end, _ in funcs:
                    sec = section_for(sections, begin)
                    if not sec or not (sec["characteristics"] & 0x20000000):
                        continue
                    size = end - begin
                    if size <= 0 or size > args.max_func_bytes:
                        continue
                    off = raw_offset(sections, begin)
                    if off is None or off + size > len(mm):
                        continue
                    for addr, isz, mnem, opstr in lite.disasm_lite(mm[off:off + size], begin):
                        if mnem == "call" and opstr.startswith("0x"):
                            try: target = int(opstr, 16)
                            except ValueError: continue
                            if target in candidate_starts:
                                callers[target].add(begin)

                for fd in function_details:
                    fd["callers_rva"] = sorted(callers.get(fd["begin_rva"], set()))
                result = {
                    "target": str(path), "sha256": digest, "size": path.stat().st_size,
                    "image_base": image_base,
                    "exception_directory": {"rva": pe.OPTIONAL_HEADER.DATA_DIRECTORY[IMAGE_EXCEPTION].VirtualAddress,
                                            "size": pe.OPTIONAL_HEADER.DATA_DIRECTORY[IMAGE_EXCEPTION].Size,
                                            "runtime_function_count": len(funcs),
                                            "counts_by_begin_section": dict(section_counts),
                                            "sum_function_range_bytes_including_overlap": total_code_bytes},
                    "sections": sections,
                    "runtime_functions": records,
                    "verified_string_targets": {hex(k): v for k, v in strings.items()},
                    "rip_relative_xrefs": sorted(xrefs, key=lambda x: (x["function_start_rva"], x["instruction_rva"])),
                    "xref_functions": function_details,
                    "limits": ["A direct RIP-relative reference proves address use, not semantic consumption.",
                               "Only RUNTIME_FUNCTION ranges are scanned; non-leaf code without pdata may be omitted.",
                               "Direct-call edges are recorded; indirect virtual/function-pointer calls remain unresolved."]}
        OUT.mkdir(parents=True, exist_ok=True)
        outpath = OUT / "o7_function_xrefs.json"
        outpath.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        map_functions = [{"begin_rva": f["begin_rva"], "end_rva": f["end_rva"],
                          "begin_va": image_base + f["begin_rva"], "size": f["size"],
                          "direct_callers_rva": f["callers_rva"], "direct_callees_rva": f["callees_rva"],
                          "selection_reason": f["selection_reason"]}
                         for f in function_details]
        string_edges = [{"string_rva": x["target_rva"], "string": x["target_name"],
                         "function_rva": x["function_start_rva"], "instruction_rva": x["instruction_rva"],
                         "edge_type": "RIP-relative LEA string address; runtime semantic role unproven"}
                        for x in xrefs]
        graph = {"schema": "o7-function-xref-map-v2", "target_sha256": digest,
                 "runtime_function_count": len(funcs), "functions": map_functions,
                 "string_xref_edges": string_edges,
                 "exploratory_numeric_candidate": {"function_rva": 0x16B30,
                     "direct_caller_rva": 0x14AC0,
                     "observation": "weighted vector accumulation and exp-like floating-point path; not proven to consume xG models"},
                 "warning": "Function-level disassembly and string xrefs are confirmed; JSB loader/consumer semantics and domain attribution remain unproven."}
        (OUT / "o7_jsb_function_map.json").write_text(json.dumps(graph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"functions={len(funcs)} xrefs={len(xrefs)} candidate_functions={len(candidate_functions)} output={outpath}")
        if args.selftest:
            if len(funcs) < 1000 or len(strings) != len(TARGETS):
                return 1
        return 0
    except Exception as exc:
        print(f"fatal: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
