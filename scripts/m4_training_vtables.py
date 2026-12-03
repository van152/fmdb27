#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recover training/player-development RTTI vftables and decode their functions."""
from __future__ import annotations
import argparse, hashlib, json, re, sqlite3, struct, sys
from pathlib import Path
from typing import Any
import fm27_config as cfg
sys.path.insert(0, str(cfg.ROOT / "tools" / "reverse_engineering"))
from o8_transfer_disasm_closure import PEView, _find_type_descriptor_rva

ATLAS = cfg.SCRATCH_DIR / "w8_deep_overnight" / "o4_plugin_v2701_rva_atlas" / "out" / "v2701_plugin_atlas.sqlite"
NEEDLES = ("TRAINING", "PLAYER_DEVELOPMENT", "ATTRIBUTE", "CONDITION", "FITNESS", "SHARPNESS", "SCHEDULE", "COACHING")


def selected_rtti(db: Path) -> list[dict[str, Any]]:
    uri = db.resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        rows = con.execute("SELECT rva,text FROM rtti_names ORDER BY rva").fetchall()
    finally:
        con.close()
    return [{"rva": int(rva), "text": text} for rva, text in rows
            if any(s in text.upper() for s in NEEDLES)]


def recover(pe: PEView, types: list[dict[str, Any]], funcs: list[dict[str, int]]) -> list[dict[str, Any]]:
    by_td = {_find_type_descriptor_rva(t["rva"]): t for t in types}
    fn_by_start = {f["begin_rva"]: f for f in funcs}
    cols: dict[int, tuple[dict[str, Any], int]] = {}
    # COL pointers are image-base-relative absolute pointers in PE data, as in O8.
    for sec in pe.sections:
        if not (int(sec["characteristics"]) & 0x40000000):
            continue
        rva, size = int(sec["virtual_address"]), int(sec["raw_size"])
        raw = pe.section_bytes(rva, size)
        for off in range(0, max(0, len(raw) - 23), 4):
            sig, obj_off, cd, td, chd, selfrva = struct.unpack_from("<IIIIII", raw, off)
            colrva = rva + off
            if sig == 1 and selfrva == colrva and td in by_td:
                cols[colrva] = (by_td[td], obj_off)
    tables: dict[int, dict[str, Any]] = {}
    for sec in pe.sections:
        if not (int(sec["characteristics"]) & 0x40000000):
            continue
        rva, size = int(sec["virtual_address"]), int(sec["raw_size"])
        raw = pe.section_bytes(rva, size)
        for off in range(0, max(0, len(raw) - 15), 8):
            colrva = struct.unpack_from("<Q", raw, off)[0] - pe.image_base
            if colrva not in cols:
                continue
            slots = []
            for j in range(1, min(65, (len(raw) - off) // 8)):
                target = struct.unpack_from("<Q", raw, off + 8*j)[0] - pe.image_base
                fn = fn_by_start.get(target)
                if fn is None:
                    break
                slots.append({"slot": j-1, "entry_rva": f"0x{target:X}", "entry_va": f"0x{pe.image_base+target:X}",
                              "end_rva": f"0x{fn['end_rva']:X}"})
            if not slots:
                continue
            typ, obj_off = cols[colrva]
            table_rva = rva + off + 8
            tables[table_rva] = {"type": typ["text"], "type_descriptor_rva": f"0x{_find_type_descriptor_rva(typ['rva']):X}",
                "col_rva": f"0x{colrva:X}", "vftable_rva": f"0x{table_rva:X}", "vftable_va": f"0x{pe.image_base+table_rva:X}",
                "object_offset": obj_off, "virtual_functions": slots,
                "recognition": "strict MSVC x64 COL: signature=1, self RVA matches, exact TypeDescriptor; entries exact RUNTIME_FUNCTION starts"}
    return sorted(tables.values(), key=lambda x: (x["type"], int(x["vftable_rva"], 16)))


def disassemble(pe: PEView, funcs: list[dict[str, int]], tables: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    from capstone.x86_const import X86_OP_IMM, X86_OP_MEM
    md = Cs(CS_ARCH_X86, CS_MODE_64); md.detail = True
    starts = sorted({int(slot["entry_rva"], 16) for t in tables for slot in t["virtual_functions"]})
    by_start = {f["begin_rva"]: f for f in funcs}
    results = {}
    for start in starts:
        fn = by_start[start]
        raw = pe.section_bytes(start, fn["end_rva"] - start)
        insns = []
        for i in md.disasm(raw, start):
            immediates = [int(o.imm) for o in i.operands if o.type == X86_OP_IMM]
            mem = [{"base": i.reg_name(o.mem.base) if o.mem.base else None,
                    "index": i.reg_name(o.mem.index) if o.mem.index else None,
                    "scale": int(o.mem.scale), "displacement": int(o.mem.disp)} for o in i.operands if o.type == X86_OP_MEM]
            direct = [f"0x{int(o.imm):X}" for o in i.operands if o.type == X86_OP_IMM and i.mnemonic in ("call", "jmp")]
            insns.append({"rva": f"0x{i.address:X}", "bytes": i.bytes.hex(), "mnemonic": i.mnemonic, "op_str": i.op_str,
                          "immediates": immediates, "memory_operands": mem, "direct_targets": direct})
        results[start] = {"start_rva": f"0x{start:X}", "start_va": f"0x{pe.image_base+start:X}",
                          "end_rva": f"0x{fn['end_rva']:X}", "size": fn["end_rva"]-start,
                          "instruction_count": len(insns), "instructions": insns}
    return results


def run(output: Path) -> dict[str, Any]:
    types = selected_rtti(ATLAS)
    pe = PEView(cfg.GAME_PLUGIN_DLL)
    funcs, meta = pe.runtime_table()
    tables = recover(pe, types, funcs)
    decoded = disassemble(pe, funcs, tables)
    for table in tables:
        for slot in table["virtual_functions"]:
            slot["disassembly"] = decoded[int(slot["entry_rva"], 16)]
    matched_names = sorted({t["type"] for t in tables})
    return {"format": "m4-training-vtables-v1", "binary": str(cfg.GAME_PLUGIN_DLL),
        "sha256": hashlib.sha256(pe.data).hexdigest(), "image_base": f"0x{pe.image_base:X}",
        "atlas": str(ATLAS), "rtti_candidate_count": len(types), "rtti_candidates": [
            {"name": t["text"], "name_rva": f"0x{t['rva']:X}", "type_descriptor_rva": f"0x{_find_type_descriptor_rva(t['rva']):X}"} for t in types],
        "runtime_function_directory": meta, "vftable_count": len(tables), "classes_with_vftables": len(matched_names),
        "unique_virtual_function_count": len(decoded), "classes": tables,
        "limits": ["Static offline analysis only; no game/editor process launched or attached.",
          "Only strict COL and exact RUNTIME_FUNCTION-start matches are included; virtual entries that point to thunks or non-start addresses may be omitted.",
          "RTTI name substring selection is a candidate filter, not semantic proof that every class implements training behavior."]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=cfg.SCRATCH_DIR / "w9_marathon" / "m4_training_vtable_deep_re" / "out" / "training_vtables.json")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    try:
        if args.selftest:
            types = selected_rtti(ATLAS)
            if not types: print("FAIL: no selected RTTI names", file=sys.stderr); return 1
            pe = PEView(cfg.GAME_PLUGIN_DLL); funcs, meta = pe.runtime_table()
            if not funcs or meta.get("valid_entry_count", 0) == 0: print("FAIL: exception directory", file=sys.stderr); return 1
            print(f"PASS: {len(types)} selected RTTI candidates; {len(funcs)} runtime functions"); return 0
        result = run(args.output)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        out = args.output.parent
        funcs = sum(len(t["virtual_functions"]) for t in result["classes"])
        report = ("# M4 第1轮：训练/球员成长类虚表静态恢复\n\n"
          f"- DLL：`{result['binary']}`\n- SHA-256：`{result['sha256']}`\n- RTTI 名称候选：{result['rtti_candidate_count']}\n"
          f"- 严格 COL 虚表：{result['vftable_count']}，涉及类：{result['classes_with_vftables']}\n"
          f"- vtable 槽位：{funcs}；唯一虚函数入口：{result['unique_virtual_function_count']}\n"
          f"- 运行函数目录有效条目：{result['runtime_function_directory'].get('valid_entry_count')}\n\n"
          "每类全部恢复槽位及函数逐条 Capstone 指令见 `training_vtables.json`。仅接受 MSVC x64 COL 的 signature/self RVA/TypeDescriptor 精确校验，以及指向 PE Runtime Function 起点的函数指针。\n\n"
          "## 证据边界\n\n静态离线分析，无进程启动/附加。筛选词命中仅表示 RTTI 候选，不证明语义；严格识别策略可能漏掉 thunk、非函数起点或不同布局的虚函数入口。")
        (out / "REPORT.md").write_text(report + "\n", encoding="utf-8")
        (out / "DONE.md").write_text(f"DONE: generated training_vtables.json; classes={result['classes_with_vftables']}, vtables={result['vftable_count']}, unique_functions={result['unique_virtual_function_count']}\n", encoding="utf-8")
        print(json.dumps({"rtti_candidates": result["rtti_candidate_count"], "vftables": result["vftable_count"], "classes": result["classes_with_vftables"], "unique_functions": result["unique_virtual_function_count"], "output": str(args.output)}))
        return 0
    except Exception as exc:
        print(f"fatal: {exc}", file=sys.stderr); return 2

if __name__ == "__main__": raise SystemExit(main())
