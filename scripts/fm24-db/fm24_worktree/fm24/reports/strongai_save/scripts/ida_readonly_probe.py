#!/usr/bin/env python3
"""Read-only IDALib probe for FM24 save-loader strings and xrefs.

The database is opened from the staged copy. The script never runs auto-analysis
and always closes the database with save=False.
"""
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
import ida_funcs
import ida_hexrays
import ida_name
import ida_segment
import idautils

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "inputs" / "ida_reference" / "fm_base.i64"
DEFAULT_TERMS = [
    "fmf.", "game_db.dat", "memory_pools.dat", "game_info.dat",
    "save_game_summary.dat", "person_db_changes.cmt", "humans.dat",
    "zstd", "zstandard", "checksum", "crc", "savegame", "save game",
    "compress", "decompress", "archive", "toc", "tad.", "tmc.",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--out", type=Path, default=ROOT / "reports" / "ida" / "save_loader_strings.json")
    ap.add_argument("--terms", nargs="*", default=DEFAULT_TERMS)
    ap.add_argument("--max-strings", type=int, default=200000)
    ap.add_argument("--decompile-limit", type=int, default=0)
    args = ap.parse_args()

    db = args.db.resolve(strict=True)
    out = args.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    terms = [x.casefold() for x in args.terms]
    idapro.enable_console_messages(True)
    started = time.time()
    rc = idapro.open_database(str(db), False)
    if rc != 0:
        print(json.dumps({"open_rc": rc, "database": str(db)}, indent=2))
        return int(rc)

    result = {"database": str(db), "open_rc": rc, "auto_analysis_enabled": False,
              "function_count": 0, "segments": [], "matched_strings": [],
              "candidate_functions": []}
    try:
        ida_auto.enable_auto(False)
        result["function_count"] = ida_funcs.get_func_qty()
        for ea in idautils.Segments():
            seg = ida_segment.getseg(ea)
            if seg:
                result["segments"].append({
                    "start": hex(int(seg.start_ea)),
                    "end": hex(int(seg.end_ea)),
                    "name": ida_segment.get_segm_name(seg),
                })

        strings = idautils.Strings()
        strings.setup()
        function_map = {}
        count = 0
        for item in strings:
            count += 1
            if count > args.max_strings:
                break
            value = str(item)
            folded = value.casefold()
            matched = [term for term in terms if term in folded]
            if not matched:
                continue
            ea = int(item.ea)
            refs = []
            for xref in idautils.XrefsTo(ea):
                from_ea = int(xref.frm)
                func = ida_funcs.get_func(from_ea)
                rec = {"from": hex(from_ea), "xref_type": int(xref.type)}
                if func:
                    start = int(func.start_ea)
                    rec["function_start"] = hex(start)
                    rec["function_end"] = hex(int(func.end_ea))
                    rec["function_name"] = ida_name.get_name(start)
                    function_map[start] = {"start": start, "end": int(func.end_ea),
                                           "name": ida_name.get_name(start)}
                refs.append(rec)
            result["matched_strings"].append({
                "ea": hex(ea), "text": value[:1000], "matched_terms": matched,
                "xrefs": refs,
            })
        result["strings_scanned"] = min(count, args.max_strings)
        result["candidate_functions"] = [
            {"start": hex(v["start"]), "end": hex(v["end"]), "name": v["name"]}
            for v in sorted(function_map.values(), key=lambda x: x["start"])
        ]

        if args.decompile_limit > 0 and function_map:
            decomp_dir = out.parent / "decompiled"
            decomp_dir.mkdir(parents=True, exist_ok=True)
            result["hexrays_available"] = bool(ida_hexrays.init_hexrays_plugin())
            result["decompiled"] = []
            if result["hexrays_available"]:
                for start, info in list(sorted(function_map.items()))[:args.decompile_limit]:
                    try:
                        cfunc = ida_hexrays.decompile(start)
                        text = str(cfunc) if cfunc else "<no decompilation>"
                        path = decomp_dir / f"sub_{start:x}.c"
                        path.write_text(text, encoding="utf-8")
                        result["decompiled"].append({"start": hex(start), "path": str(path),
                                                     "bytes": len(text.encode("utf-8"))})
                    except Exception as exc:
                        result["decompiled"].append({"start": hex(start), "error": repr(exc)})

        result["elapsed_seconds"] = round(time.time() - started, 3)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"database": str(db), "function_count": result["function_count"],
                          "segment_count": len(result["segments"]),
                          "strings_scanned": result.get("strings_scanned", 0),
                          "matched_strings": len(result["matched_strings"]),
                          "candidate_functions": len(result["candidate_functions"]),
                          "out": str(out), "elapsed_seconds": result["elapsed_seconds"]},
                         ensure_ascii=False, indent=2))
        return 0
    finally:
        idapro.close_database(save=False)


if __name__ == "__main__":
    raise SystemExit(main())