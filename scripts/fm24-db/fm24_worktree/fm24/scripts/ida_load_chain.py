#!/usr/bin/env python3
"""Read-only IDA static analysis for the FM24 save/member load chain (b37).

Opens an existing IDA database (default ``ida/fm.i64``) or a raw PE, decompiles
requested VAs with Hex-Rays, walks caller chains, and reports xrefs / referenced
strings. The database is opened without saving, so nothing under ``ida/`` is
modified; the game is never launched. All output is written below
``reports/save_decode/ida/load_chain/`` (override with ``--out``).

Usage (PowerShell):
    python -I scripts/ida_load_chain.py --focus 0x1418BDB40 --callers 0x1418BDB40
    python -I scripts/ida_load_chain.py --imm 0x2E666D66 --utf16 game_db.dat
    python -I scripts/ida_load_chain.py --db input/fm.exe --pe input/fm.exe --focus 0x1418BDB40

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
import ida_idaapi  # noqa: E402
import ida_segment  # noqa: E402
import ida_ua  # noqa: E402
import idautils  # noqa: E402
import idc  # noqa: E402


def parse_va(text: str) -> int:
    return int(text, 16) if text.lower().startswith("0x") else int(text, 16)


def func_record(ea: int) -> dict[str, object] | None:
    f = ida_funcs.get_func(ea)
    if not f:
        return None
    return {"start": hex(f.start_ea), "end": hex(f.end_ea),
            "name": ida_funcs.get_func_name(f.start_ea)}


def owner_bounds(va: int, pe_path: Path | None) -> tuple[int, int] | None:
    """PE unwind-table function bounds (focus_disasm) as an IDA-independent fallback."""
    if pe_path is None:
        return None
    try:
        import focus_disasm
        if pe_path is not None:
            focus_disasm.set_pe(pe_path)
        rec = focus_disasm.owner(va)
        if not rec:
            return None
        return rec[0] + focus_disasm.IMAGE_BASE, rec[1] + focus_disasm.IMAGE_BASE
    except Exception:
        return None


def ensure_function(va: int, pe_path: Path | None) -> int | None:
    """Return the function start covering VA, decoding it from unwind bounds when needed.

    The saved IDA database may hold a function record without decoded instruction
    bytes; Hex-Rays then returns a single ``JUMPOUT``. Decoding the whole function
    body every time (what ``ida_focus.py`` does) makes the decompilation real.
    """
    start: int | None = None
    rec = func_record(va)
    if rec:
        start = int(rec["start"], 16)
    bounds = owner_bounds(va, pe_path)
    if start is None:
        if not bounds:
            return None
        start, end = bounds
        if ida_funcs.get_func(start) is None:
            ida_funcs.add_func(start, end)
    else:
        end = int(rec["end"], 16) if rec else start
        if bounds and bounds[0] == start:
            end = max(end, bounds[1])
    ea = start
    while ea < end:
        size = ida_ua.create_insn(ea)
        ea += size or 1
    ida_auto.enable_auto(True)
    ida_auto.plan_and_wait(start, end)
    ida_auto.enable_auto(False)
    return start if ida_funcs.get_func(start) else None


def disasm_window(va: int, before: int = 0x20, after: int = 0x40) -> list[dict[str, str]]:
    lines: list[dict[str, str]] = []
    for ea in idautils.Heads(va - before, va + after):
        text = idc.generate_disasm_line(ea, 0) or ""
        if not text:
            continue
        size = max(1, min(16, ida_bytes.get_item_size(ea)))
        raw = ida_bytes.get_bytes(ea, size) or b""
        lines.append({"va": hex(ea), "bytes": raw.hex(), "disasm": text})
    return lines


def decompile(va: int, out_dir: Path) -> dict[str, object]:
    start = ida_funcs.get_func(va)
    result: dict[str, object] = {"requested_va": hex(va)}
    if not start:
        result["error"] = "no function at VA"
        return result
    result.update(func_record(start.start_ea) or {})
    text = None
    if ida_hexrays.init_hexrays_plugin():
        try:
            cfunc = ida_hexrays.decompile(start.start_ea, flags=ida_hexrays.DECOMP_NO_WAIT)
            text = str(cfunc) if cfunc else "Decompilation returned None"
        except Exception:
            text = traceback.format_exc()
    elif not ida_hexrays.init_hexrays_plugin():
        text = "Hex-Rays unavailable"
    if text is not None:
        path = out_dir / f"function_{start.start_ea:x}.c"
        path.write_text(text, encoding="utf8")
        result["decompilation_file"] = str(path)
    refs = []
    for x in idautils.XrefsTo(start.start_ea):
        refs.append({"from": hex(x.frm), "function": func_record(x.frm)})
    result["xrefs_to_start"] = refs[:64]
    in_fn_refs = []
    for ea in idautils.FuncItems(start.start_ea):
        for x in idautils.XrefsTo(ea):
            in_fn_refs.append({"target": hex(ea), "from": hex(x.frm),
                               "function": func_record(x.frm)})
    result["xrefs_to_body"] = in_fn_refs[:64]
    callees = set()
    for ea in idautils.FuncItems(start.start_ea):
        for target in idautils.CodeRefsFrom(ea, False):
            rec = func_record(target)
            if rec:
                callees.add((int(rec["start"], 16), rec["name"]))
    result["callees"] = [{"start": hex(a), "name": n} for a, n in sorted(callees)]
    strings = []
    for ea in idautils.FuncItems(start.start_ea):
        for target in idautils.DataRefsFrom(ea):
            text_value = idc.get_strlit_contents(target, -1, idc.STRTYPE_C)
            if text_value:
                strings.append({"va": hex(target), "text": text_value[:300].decode(
                    "utf-8", "replace")})
    result["data_string_refs"] = strings[:64]
    return result


def caller_tree(va: int, depth: int, max_fanout: int) -> dict[str, object]:
    seen: set[int] = set()

    def walk(address: int, level: int) -> dict[str, object]:
        node: dict[str, object] = func_record(address) or {"start": hex(address)}
        if level >= depth or address in seen:
            node["callers"] = "depth-limit" if level >= depth else "cycle"
            return node
        seen.add(address)
        callers = []
        for x in idautils.XrefsTo(address):
            if not func_record(x.frm):
                continue
            callers.append(walk(int(func_record(x.frm)["start"], 16), level + 1))
        node["callers"] = callers[:max_fanout]
        if len(callers) > max_fanout:
            node["callers_truncated_from"] = len(callers)
        return node

    return walk(va, 0)


def search_immediate(value: int, width: int) -> list[dict[str, object]]:
    pattern = value.to_bytes(width, "little")
    hits = []
    for i in range(ida_segment.get_segm_qty()):
        seg = ida_segment.getnseg(i)
        if not seg:
            continue
        if ida_segment.get_segm_class(seg) not in ("CODE", "UNK", None):
            continue
        ea = ida_bytes.find_bytes(pattern, seg.start_ea, range_end=seg.end_ea)
        while ea != ida_idaapi.BADADDR:
            hits.append({"va": hex(ea), "segment": ida_segment.get_segm_name(seg),
                         "function": func_record(ea),
                         "disasm": (idc.generate_disasm_line(ea, 0) or "")[:120]})
            ea = ida_bytes.find_bytes(pattern, ea + 1, range_end=seg.end_ea)
    return hits[:200]


def search_utf16(text: str) -> list[dict[str, object]]:
    hits = []
    for encoding, label in (("utf-16-le", "utf-16-le"), ("ascii", "ascii")):
        pattern = text.encode(encoding)
        for i in range(ida_segment.get_segm_qty()):
            seg = ida_segment.getnseg(i)
            if not seg:
                continue
            ea = ida_bytes.find_bytes(pattern, seg.start_ea, range_end=seg.end_ea)
            while ea != ida_idaapi.BADADDR:
                refs = [{"from": hex(x.frm), "function": func_record(x.frm)}
                        for x in idautils.XrefsTo(ea)]
                hits.append({"encoding": label, "va": hex(ea),
                             "segment": ida_segment.get_segm_name(seg),
                             "xrefs": refs[:32]})
                ea = ida_bytes.find_bytes(pattern, ea + 1, range_end=seg.end_ea)
                if len(hits) > 200:
                    break
    return hits


def search_strings(keywords: list[str]) -> list[dict[str, object]]:
    wanted = [k.lower() for k in keywords]
    out = []
    strings = idautils.Strings()
    strings.setup()
    for item in strings:
        text = str(item)
        low = text.lower()
        if not any(k in low for k in wanted):
            continue
        refs = [{"from": hex(x.frm), "function": func_record(x.frm)}
                for x in idautils.XrefsTo(item.ea)]
        out.append({"va": hex(item.ea), "text": text[:200], "xrefs": refs[:32]})
    return out


def search_names(keywords: list[str], limit: int = 400) -> list[dict[str, object]]:
    """Search IDA names (functions, vftables, RTTI labels) for substrings."""
    wanted = [k.lower() for k in keywords]
    out = []
    for ea, name in idautils.Names():
        low = name.lower()
        if not any(k in low for k in wanted):
            continue
        refs = [{"from": hex(x.frm), "function": func_record(x.frm)}
                for x in idautils.XrefsTo(ea)]
        out.append({"va": hex(ea), "name": name, "xrefs": refs[:24]})
        if len(out) >= limit:
            break
    return out


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only IDA load-chain analysis (opens without saving).")
    parser.add_argument("--db", default="ida/fm.i64",
                        help="IDA database or raw binary to open (default ida/fm.i64)")
    parser.add_argument("--pe", default="input/fm.exe",
                        help="PE whose unwind table supplies function bounds (default input/fm.exe)")
    parser.add_argument("--focus", nargs="*", default=[],
                        help="VAs to define+decompile (hex, e.g. 0x1418BDB40)")
    parser.add_argument("--callers", nargs="*", default=[],
                        help="VAs whose caller tree is walked (hex)")
    parser.add_argument("--depth", type=int, default=2, help="caller-tree depth (default 2)")
    parser.add_argument("--max-fanout", type=int, default=12, help="callers kept per node")
    parser.add_argument("--imm", nargs="*", default=[],
                        help="immediate constants to byte-search, optional 'hex:width' (default width 4)")
    parser.add_argument("--utf16", nargs="*", default=[],
                        help="member/string names to byte-search as UTF-16LE and ASCII")
    parser.add_argument("--strings", nargs="*", default=[],
                        help="IDA-string keyword search (substring, case-insensitive)")
    parser.add_argument("--names", nargs="*", default=[],
                        help="IDA name/vftable/RTTI keyword search (substring, case-insensitive)")
    parser.add_argument("--out", default="reports/save_decode/ida/load_chain",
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
    pe_path = None
    if args.pe:
        pe_path = Path(args.pe)
        if not pe_path.is_absolute():
            pe_path = ROOT / pe_path
        if not pe_path.exists():
            pe_path = None

    report: dict[str, object] = {
        "db": str(source), "pe": str(pe_path) if pe_path else None,
        "note": "read-only static analysis; database opened without saving; game never launched",
        "focus": [], "caller_trees": [], "immediates": {}, "utf16": {}, "strings": {},
    }

    print(f"Opening {source} (read-only, no save)", flush=True)
    idapro.enable_console_messages(True)
    open_opts = None
    if source.suffix != ".i64":
        open_opts = f'-o{ROOT / "ida" / (source.stem + "_load_chain.i64")} -a-'
    rc = idapro.open_database(str(source), False, open_opts) if open_opts else \
        idapro.open_database(str(source), False)
    print("open_database rc", rc, "functions", ida_funcs.get_func_qty(), flush=True)
    if rc:
        print(f"error: IDA open_database returned {rc}", file=sys.stderr)
        return 2
    ida_auto.enable_auto(False)

    for text in args.focus:
        va = parse_va(text)
        if ensure_function(va, pe_path) is None:
            report["focus"].append({"requested_va": hex(va), "error": "no function owner"})
            continue
        record = decompile(va, out_dir)
        record["disasm_window"] = disasm_window(va)
        report["focus"].append(record)
        print(f"focus {hex(va)} -> {record.get('start')} {record.get('name')}", flush=True)

    for text in args.callers:
        va = parse_va(text)
        start = ensure_function(va, pe_path)
        if start is None:
            report["caller_trees"].append({"requested_va": hex(va), "error": "no function owner"})
            continue
        tree = caller_tree(start, args.depth, args.max_fanout)
        tree["requested_va"] = hex(va)
        report["caller_trees"].append(tree)
        print(f"callers {hex(start)} depth={args.depth}", flush=True)

    for spec in args.imm:
        if ":" in spec:
            value_text, width_text = spec.split(":", 1)
            width = int(width_text)
        else:
            value_text, width = spec, 4
        value = int(value_text, 16) if value_text.lower().startswith("0x") else int(value_text, 16)
        hits = search_immediate(value, width)
        report["immediates"][f"{value_text}:{width}"] = hits
        print(f"imm {value_text} width {width}: {len(hits)} hits", flush=True)
        for hit in hits[:8]:
            print("   ", json.dumps(hit, ensure_ascii=False)[:220], flush=True)

    for name in args.utf16:
        hits = search_utf16(name)
        report["utf16"][name] = hits
        print(f"utf16/ascii {name!r}: {len(hits)} hits", flush=True)

    if args.strings:
        hits = search_strings(args.strings)
        report["strings"] = hits
        print(f"string keyword hits: {len(hits)}", flush=True)
        for hit in hits[:20]:
            print("   ", json.dumps(hit, ensure_ascii=False)[:220], flush=True)

    if args.names:
        hits = search_names(args.names)
        report["names"] = hits
        print(f"name keyword hits: {len(hits)}", flush=True)
        for hit in hits[:40]:
            print("   ", json.dumps(hit, ensure_ascii=False)[:240], flush=True)

    path = out_dir / "load_chain.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("report:", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
