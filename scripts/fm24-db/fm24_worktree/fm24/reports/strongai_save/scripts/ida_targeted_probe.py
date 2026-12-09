#!/usr/bin/env python3
"""Targeted, read-only byte search in the staged FM24 IDA database."""
from __future__ import annotations
import argparse
import json
import os
import sys
import time
from pathlib import Path

IDALIB_PYTHON = Path(r"<ida-root> Professional 9.4\idalib\python")
if str(IDALIB_PYTHON) not in sys.path:
    sys.path.insert(0, str(IDALIB_PYTHON))
import idapro
import ida_auto
import ida_bytes
import ida_funcs
import ida_hexrays
import ida_name
import ida_segment
import idautils
import ida_idaapi

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "inputs" / "ida_reference" / "fm_base.i64"
OUT = ROOT / "reports" / "ida" / "targeted_save_loader_probe.json"
TERMS = [
    b"game_db.dat", b"memory_pools.dat", b"game_info.dat",
    b"save_game_summary.dat", b"person_db_changes.cmt", b"humans.dat",
    b"fmf.", b"tad.", b"tmc.", b"ZSTD_decompress", b"ZSTD_decompressStream",
    b"ZSTD_getFrameContentSize", b"ZSTD_findFrameCompressedSize", b"ZSTD_isError",
    b"ZSTD_createDStream", b"ZSTD_compress", b"SMALL_OBJECT_POOL",
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DB)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--max-hits", type=int, default=100)
    ap.add_argument("--decompile-limit", type=int, default=60)
    args = ap.parse_args()
    db = args.db.resolve(strict=True)
    out = args.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    idapro.enable_console_messages(True)
    started = time.time()
    rc = idapro.open_database(str(db), False)
    if rc != 0:
        print(json.dumps({"open_rc": rc, "db": str(db)}))
        return int(rc)
    result = {"db": str(db), "open_rc": rc, "auto_analysis": False,
              "function_count": 0, "segments": [], "patterns": [], "candidate_functions": []}
    try:
        ida_auto.enable_auto(False)
        result["function_count"] = ida_funcs.get_func_qty()
        segments = []
        for ea in idautils.Segments():
            seg = ida_segment.getseg(ea)
            if seg:
                rec = {"start": int(seg.start_ea), "end": int(seg.end_ea),
                       "name": ida_segment.get_segm_name(seg), "perm": int(seg.perm)}
                segments.append(rec)
                result["segments"].append({k: (hex(v) if k in ("start", "end") else v) for k, v in rec.items()})
        functions = {}
        for term in TERMS:
            pattern_hits = []
            for seg in segments:
                start, end = seg["start"], seg["end"]
                ea = ida_bytes.find_bytes(term, start, range_end=end)
                while ea != ida_idaapi.BADADDR and len(pattern_hits) < args.max_hits:
                    func = ida_funcs.get_func(ea)
                    hit = {"ea": hex(int(ea)), "segment": seg["name"], "term": term.decode("ascii", "replace")}
                    if func:
                        fs = int(func.start_ea)
                        hit["function_start"] = hex(fs)
                        hit["function_end"] = hex(int(func.end_ea))
                        hit["function_name"] = ida_name.get_name(fs)
                        functions[fs] = {"start": fs, "end": int(func.end_ea), "name": ida_name.get_name(fs)}
                    xrefs = []
                    for xr in idautils.XrefsTo(ea):
                        xfunc = ida_funcs.get_func(xr.frm)
                        xr_rec = {"from": hex(int(xr.frm)), "type": int(xr.type)}
                        if xfunc:
                            xfs = int(xfunc.start_ea)
                            xr_rec["function_start"] = hex(xfs)
                            xr_rec["function_name"] = ida_name.get_name(xfs)
                            functions[xfs] = {"start": xfs, "end": int(xfunc.end_ea), "name": ida_name.get_name(xfs)}
                        xrefs.append(xr_rec)
                    hit["xrefs"] = xrefs
                    pattern_hits.append(hit)
                    ea = ida_bytes.find_bytes(term, ea + 1, range_end=end)
            result["patterns"].append({"term": term.decode("ascii", "replace"), "hits": pattern_hits})
        ordered_functions = sorted(functions.values(), key=lambda x: x["start"])
        result["candidate_functions"] = [{"start": hex(x["start"]), "end": hex(x["end"]), "name": x["name"]} for x in ordered_functions]
        result["hexrays_available"] = bool(ida_hexrays.init_hexrays_plugin())
        result["decompiled"] = []
        if result["hexrays_available"]:
            ddir = out.parent / "decompiled"
            ddir.mkdir(parents=True, exist_ok=True)
            for f in ordered_functions[:args.decompile_limit]:
                try:
                    cfunc = ida_hexrays.decompile(f["start"])
                    text = str(cfunc) if cfunc else ""
                    path = ddir / f"sub_{f['start']:x}.c"
                    path.write_text(text, encoding="utf-8")
                    result["decompiled"].append({"start": hex(f["start"]), "path": str(path), "bytes": len(text.encode("utf-8"))})
                except Exception as exc:
                    result["decompiled"].append({"start": hex(f["start"]), "error": repr(exc)})
        result["elapsed_seconds"] = round(time.time() - started, 3)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"function_count": result["function_count"], "segment_count": len(segments),
                          "pattern_hit_counts": {x["term"]: len(x["hits"]) for x in result["patterns"]},
                          "candidate_functions": len(ordered_functions), "decompiled": len(result["decompiled"]),
                          "elapsed_seconds": result["elapsed_seconds"], "out": str(out)}, indent=2))
        return 0
    finally:
        idapro.close_database(save=False)

if __name__ == "__main__":
    raise SystemExit(main())