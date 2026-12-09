#!/usr/bin/env python3
"""Read-only IDA helper: force-define + decompile VAs that IDA has no function for.

Why this exists (b36): the FM24 person-record reader/writer handlers are reached
through C++ secondary vtables in ``.sdata``. IDA's function list and the PE
unwind table do not always cover them, so ``scripts/ida_load_chain.py`` reports
"no function owner". This script creates a function at the requested VA, decodes
its instructions, and decompiles it with Hex-Rays.

The database is opened **without saving** (nothing under ``ida/`` is modified)
and the game/editor is never launched. Every artifact is written below the
workspace (default ``reports/dbdat_decode/ida/people_decompile``).

Usage (PowerShell):
    python -I scripts/ida_people_decompile.py --va 0x14216DCC0 --va 0x142101F90
    python -I scripts/ida_people_decompile.py --va 0x14216DCC0 --span 0x800 --out reports/x

Exit codes: 0 = analysis completed, 2 = usage / open / fatal error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDA_HOME = Path(r"<ida-root> Professional 9.4")
os.environ["IDADIR"] = str(IDA_HOME)
os.environ.setdefault("PYTHONPATH", str(IDA_HOME / "idalib" / "python"))
sys.dont_write_bytecode = True
if str(IDA_HOME / "idalib" / "python") not in sys.path:
    sys.path.insert(0, str(IDA_HOME / "idalib" / "python"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import idapro  # noqa: E402
import ida_auto  # noqa: E402
import ida_bytes  # noqa: E402
import ida_funcs  # noqa: E402
import ida_hexrays  # noqa: E402
import ida_segment  # noqa: E402
import ida_ua  # noqa: E402
import idautils  # noqa: E402
import idc  # noqa: E402


def va_of(text: str) -> int:
    return int(text, 16)


def func_record(ea: int) -> dict[str, object] | None:
    func = ida_funcs.get_func(ea)
    if not func:
        return None
    return {"start": hex(func.start_ea), "end": hex(func.end_ea),
            "name": ida_funcs.get_func_name(func.start_ea)}


def ensure_function(va: int, span: int) -> int | None:
    """Define a function at VA when IDA knows none; return its start."""
    existing = ida_funcs.get_func(va)
    if existing:
        start, end = existing.start_ea, existing.end_ea
    else:
        start = va
        end = va + span
        if ida_funcs.get_func(start) is None:
            ida_funcs.add_func(start, end)
        rec = ida_funcs.get_func(va)
        if rec is None:
            return None
        start, end = rec.start_ea, rec.end_ea
    ea = start
    while ea < end:
        size = ida_ua.create_insn(ea)
        ea += size or 1
    ida_auto.enable_auto(True)
    ida_auto.plan_and_wait(start, end)
    ida_auto.enable_auto(False)
    return start


def disasm(start: int, count: int) -> list[str]:
    lines: list[str] = []
    ea = start
    for _ in range(count):
        text = idc.generate_disasm_line(ea, 0) or ""
        lines.append(f"{ea:#x}  {text}")
        size = ida_bytes.get_item_size(ea) or 1
        ea += max(1, min(size, 16))
        if ea >= idc.get_segm_end(start):
            break
    return lines


def segment_of(va: int) -> str | None:
    seg = ida_segment.getseg(va)
    return ida_segment.get_segm_name(seg) if seg else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default="ida/fm.i64", help="IDA database (default ida/fm.i64)")
    parser.add_argument("--va", action="append", required=True,
                        help="virtual address to define+decompile (hex, repeatable)")
    parser.add_argument("--span", type=lambda s: int(s, 0), default=0x600,
                        help="function-size guess when IDA has no function (default 0x600)")
    parser.add_argument("--disasm", type=int, default=0, help="also print N raw instructions")
    parser.add_argument("--out", default="reports/dbdat_decode/ida/people_decompile",
                        help="workspace output directory")
    args = parser.parse_args()

    out_dir = (ROOT / args.out).resolve()
    if not out_dir.is_relative_to(ROOT):
        print(f"error: --out must stay inside the workspace: {out_dir}", file=sys.stderr)
        return 2
    out_dir.mkdir(parents=True, exist_ok=True)

    source = Path(args.db)
    if not source.is_absolute():
        source = ROOT / source
    if not source.exists():
        print(f"error: --db not found: {source}", file=sys.stderr)
        return 2

    print(f"Opening {source} (read-only, no save)", flush=True)
    idapro.enable_console_messages(True)
    rc = idapro.open_database(str(source), False)
    if rc:
        print(f"error: open_database rc={rc}", file=sys.stderr)
        return 2
    report: dict[str, object] = {"db": str(source), "functions": []}
    hexrays = ida_hexrays.init_hexrays_plugin()
    report["hexrays"] = bool(hexrays)
    for va_text in args.va:
        va = va_of(va_text)
        entry: dict[str, object] = {"cell_va": hex(va), "segment": segment_of(va)}
        try:
            start = ensure_function(va, args.span)
        except Exception:
            start = None
            entry["ensure_error"] = traceback.format_exc()
        if start is None:
            entry["error"] = "could not define or find a function"
            report["functions"].append(entry)
            print(json.dumps(entry), flush=True)
            continue
        entry.update(func_record(start) or {})
        entry["known_before"] = start != va
        if args.disasm:
            entry["disasm"] = disasm(start, args.disasm)
        if hexrays:
            try:
                cfunc = ida_hexrays.decompile(start, flags=ida_hexrays.DECOMP_NO_WAIT)
                text = str(cfunc) if cfunc else "Decompilation returned None"
            except Exception:
                text = traceback.format_exc()
            path = out_dir / f"function_{start:x}.c"
            path.write_text(text, encoding="utf8")
            entry["decompilation_file"] = str(path)
            entry["decompilation_head"] = text[:400]
            print(f"=== {hex(start)} -> {path.name} ({len(text)} bytes)", flush=True)
            print(text[:1500], flush=True)
        entry["xrefs_to"] = [hex(x.frm) for x in idautils.XrefsTo(start)][:32]
        entry["callees"] = [hex(t) for t in
                            {t for ea in idautils.FuncItems(start)
                             for t in idautils.CodeRefsFrom(ea, False)}][:96]
        report["functions"].append(entry)
    (out_dir / "decompile_report.json").write_text(
        json.dumps(report, indent=1, ensure_ascii=False), encoding="utf8")
    print(f"report: {out_dir / 'decompile_report.json'}", flush=True)
    idapro.close_database(False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
