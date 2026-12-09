#!/usr/bin/env python3
"""b38: same-scale census of an *existing* IDA database (read-only, never saved).

Purpose: put ``ida/editor_merge_v2.i64`` and the freshly rebuilt
``ida/editor_rebuild.i64`` on one measuring stick, so the rebuild can be judged
(function count, naming ratio, xref density, anchor coverage, segment layout)
without trusting either database's own bookkeeping.

The database is opened with ``run_auto=False`` and closed with ``save=False``;
nothing is written back.  Output is one JSON file plus a stdout summary.

Usage:
    python -I scripts/b38_idb_census.py --idb ida/editor_merge_v2.i64 \
        --out reports/editor_gen/editor_merge_v2_census.json

Exit codes: 0 = census written, 1 = database opened but census degraded,
2 = usage/fatal (missing file, idalib unavailable, open failed).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDA_DIR = Path(r"<ida-root> Professional 9.4")
IDALIB_PY = IDA_DIR / "idalib" / "python"

DEFAULT_ANCHORS = [
    0x14482E020,  # entry point (.xtls)
    0x144067A80, 0x144068C00, 0x14408E3B0,          # afe. container
    0x141CF5F10, 0x141CF6135, 0x141CF6580,          # crrp / afms-dfms builders
    0x141CAC820,                                    # enum builder call site
    0x1407C5A20, 0x141430CE0, 0x1414EB608,          # fmf/lsop/validation
    0x141758450, 0x1412162C0, 0x1415F7F50,          # leaf / lcg
    0x14156C2C0, 0x1426BBC9E,                       # enum name dispatch / dispatcher
]

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def log(msg: str) -> None:
    print(f"[{time.time() - T0:8.1f}s] {msg}", flush=True)


def main(argv: list[str] | None = None) -> int:
    global T0
    T0 = time.time()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--idb", required=True, help="path to .i64 database")
    ap.add_argument("--out", required=True, help="JSON output path")
    ap.add_argument("--anchors", default="", help="extra anchor VAs, comma separated (hex ok)")
    args = ap.parse_args(argv)

    idb = (ROOT / args.idb) if not Path(args.idb).is_absolute() else Path(args.idb)
    if not idb.exists():
        log(f"FATAL: database not found: {idb}")
        return 2
    out = (ROOT / args.out) if not Path(args.out).is_absolute() else Path(args.out)

    if not IDALIB_PY.exists():
        log(f"FATAL: idalib python path missing: {IDALIB_PY}")
        return 2
    sys.path.insert(0, str(IDALIB_PY))
    import idapro  # noqa: E402

    log(f"idapro version {idapro.get_library_version()}")
    rc = idapro.open_database(str(idb), False)
    log(f"open_database rc={rc}")
    if rc != 0:
        return 2

    try:
        import ida_funcs
        import ida_name
        import ida_segment
        import idautils
        import idc

        funcs = list(idautils.Functions())
        log(f"functions: {len(funcs)}")

        named, libfuncs = 0, 0
        for f in funcs:
            nm = ida_name.get_name(f) or ""
            if not nm.startswith(("sub_", "nullsub_", "j_sub_", "unknown_")):
                named += 1
            try:
                if ida_funcs.is_libfunc(f):
                    libfuncs += 1
            except Exception:
                pass

        segs = []
        for s in idautils.Segments():
            sg = ida_segment.getseg(s)
            segs.append({
                "name": ida_segment.get_segm_name(sg),
                "start": hex(sg.start_ea), "end": hex(sg.end_ea),
                "size": sg.end_ea - sg.start_ea,
                "perm": sg.perm, "type": sg.type,
            })

        t_x = time.time()
        edges = 0
        for f in funcs:
            for ea in idautils.FuncItems(f):
                for _ in idautils.CodeRefsFrom(ea, True):
                    edges += 1
        log(f"code-xref edges {edges} in {time.time() - t_x:.1f}s")

        anchors = list(DEFAULT_ANCHORS)
        for tok in args.anchors.split(","):
            tok = tok.strip()
            if tok:
                anchors.append(int(tok, 0))
        anchor_report = []
        for va in anchors:
            try:
                fn = ida_funcs.get_func(va)
            except Exception:
                fn = None
            e = {"va": hex(va)}
            if fn:
                e.update({
                    "func": hex(fn.start_ea), "func_end": hex(fn.end_ea),
                    "name": ida_name.get_name(fn.start_ea),
                    "at_head": fn.start_ea == va,
                    "xrefs_to": sum(1 for _ in idautils.XrefsTo(fn.start_ea)),
                    "items": sum(1 for _ in idautils.FuncItems(fn.start_ea)),
                })
            else:
                raw = idc.get_bytes(va, 8)
                e["in_function"] = False
                e["bytes"] = raw.hex() if raw else None
                e["xrefs_to_addr"] = sum(1 for _ in idautils.XrefsTo(va))
            anchor_report.append(e)

        names = {
            "file_type": _safe(lambda: idc.get_inf_attr(idc.INF_FILETYPE)),
            "imagebase": _safe(lambda: hex(idc.get_inf_attr(idc.INF_IMAGEBASE))),
            "proc": _safe(lambda: idc.get_inf_attr(idc.INF_PROCNAME)),
            "compiler": _safe(lambda: idc.get_inf_attr(idc.INF_COMPILER)),
        }

        result = {
            "script": "scripts/b38_idb_census.py",
            "idb": str(idb),
            "idb_relative": str(idb.relative_to(ROOT)) if str(idb).startswith(str(ROOT)) else str(idb),
            "idb_size": idb.stat().st_size,
            "functions": len(funcs),
            "named_functions": named,
            "lib_functions": libfuncs,
            "code_xref_edges": edges,
            "xref_edges_per_function": round(edges / max(1, len(funcs)), 3),
            "segments": segs,
            "anchors": anchor_report,
            "info": names,
            "elapsed_s": round(time.time() - T0, 1),
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        log(f"wrote {out} funcs={len(funcs)} named={named} edges={edges}")
        return 0
    finally:
        try:
            idapro.close_database(save=False)
            log("closed (save=False)")
        except Exception as exc:  # pragma: no cover
            log(f"close failed: {exc!r}")


def _safe(fn):
    try:
        return fn()
    except Exception as exc:
        return {"error": repr(exc)}


if __name__ == "__main__":
    raise SystemExit(main())
