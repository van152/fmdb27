#!/usr/bin/env python3
"""Read-only IDA queries for the FM24 save-loading chain (b37).

Opens an existing .i64 database without saving it (read-only), and answers
targeted questions: decompile VAs, list callers, and search for code that
references a list of VAs or immediates. Output goes to
reports/save_decode/ida/; the database directory is never written.

Usage:
  python -I scripts/ida_save_chain.py decompile 0x1418BDB40 0x1418BF820
  python -I scripts/ida_save_chain.py callers 0x1418BDB40 0x1418BF390
  python -I scripts/ida_save_chain.py xrefs 0x1418BDB40
  python -I scripts/ida_save_chain.py search 0x2e666d66 --range 0x140000000:0x14557f000
  python -I scripts/ida_save_chain.py scan-calls --targets 0x1418BDB40,0x1452AE890

--db defaults to ida/fm.i64. Exit codes: 0 ok, 1 no result, 2 usage/fatal.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDA_HOME = Path(r"<ida-root> Professional 9.4")
OUT_DIR = ROOT / "reports" / "save_decode" / "ida"
os.environ.setdefault("IDADIR", str(IDA_HOME))
sys.path.insert(0, str(IDA_HOME / "idalib" / "python"))
sys.dont_write_bytecode = True

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def parse_va(text: str) -> int:
    return int(text, 16) if text.lower().startswith("0x") else int(text, 16)


def open_db(path: Path):
    import idapro

    idapro.enable_console_messages(False)
    rc = idapro.open_database(str(path), False, None)
    if rc:
        raise SystemExit(f"could not open {path}: rc={rc}")
    # Deliberately no auto-analysis: callers only ever read existing items.
    import ida_auto

    ida_auto.enable_auto(False)
    return idapro


def fmt_func(ea: int) -> dict[str, object] | None:
    import ida_funcs

    func = ida_funcs.get_func(ea)
    if not func:
        return None
    return {"start": hex(func.start_ea), "end": hex(func.end_ea),
            "name": ida_funcs.get_func_name(func.start_ea)}


def ensure_function(va: int) -> int:
    """Make sure instructions exist for the function containing va.

    The IDB is opened read-only and never saved, so this only affects the
    in-memory session. Some regions of ida/fm.i64 exist as declared functions
    but were never decoded; without decoded instructions Hex-Rays returns
    JUMPOUT. Bounds come from the PE unwind table (focus_disasm.owner).
    """
    import ida_bytes
    import ida_funcs
    import ida_ua

    func = ida_funcs.get_func(va)
    start = func.start_ea if func else va
    end = func.end_ea if func else None
    if end is None:
        try:
            sys.path.insert(0, str(ROOT / "scripts"))
            from focus_disasm import IMAGE_BASE, owner

            record = owner(va)
            if record is not None:
                start, end = record[0] + IMAGE_BASE, record[1] + IMAGE_BASE
        except Exception:  # noqa: BLE001 - fall back to a small window
            pass
        end = end or min(va + 0x400, 0x14557f000)
    ea = start
    while ea < end:
        if not ida_bytes.is_code(ida_bytes.get_flags(ea)):
            size = ida_ua.create_insn(ea)
            ea += size or 1
        else:
            ea += max(1, ida_bytes.get_item_size(ea))
    if ida_funcs.get_func(start) is None:
        ida_funcs.add_func(start, end)
    return start


def decompile(ea: int) -> str:
    import ida_hexrays

    if not ida_hexrays.init_hexrays_plugin():
        return "Hex-Rays unavailable"
    try:
        cfunc = ida_hexrays.decompile(ea)
        return str(cfunc) if cfunc else "decompile returned None"
    except Exception as exc:  # noqa: BLE001 - report per function
        return f"DECOMPILATION ERROR: {type(exc).__name__}: {exc}"


def cmd_decompile(args) -> int:
    written = []
    results = []
    for va in map(parse_va, args.vas):
        va = ensure_function(va)
        text = decompile(va)
        target = OUT_DIR / f"b37_{va:x}.c"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        results.append({"va": hex(va), "function": fmt_func(va), "file": str(target),
                        "chars": len(text), "head": text[:400]})
        written.append(str(target))
        print(f"{hex(va)} -> {target} ({len(text)} chars)")
    (OUT_DIR / "b37_decompile_index.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("index:", OUT_DIR / "b37_decompile_index.json")
    return 0 if written else 1


def cmd_xrefs(args) -> int:
    import idautils

    out = []
    for va in map(parse_va, args.vas):
        entries = []
        for ref in idautils.XrefsTo(va):
            entries.append({"from": hex(ref.frm), "type": ref.type,
                            "function": fmt_func(ref.frm)})
        out.append({"target": hex(va), "xref_count": len(entries), "xrefs": entries[:200]})
        print(f"{hex(va)}: {len(entries)} xrefs")
        for entry in entries[:20]:
            print(f"   {entry['from']} type={entry['type']} in {entry['function']}")
    (OUT_DIR / "b37_xrefs.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if any(row["xref_count"] for row in out) else 1


def cmd_callers(args) -> int:
    """List direct call/jump sites (code xrefs) that target each VA."""
    import idautils

    interesting = {15, 16, 17, 18, 19, 21}  # near_call, far_call, near_jump, ...
    out = []
    for va in map(parse_va, args.vas):
        rows = []
        for ref in idautils.XrefsTo(va):
            if ref.type not in interesting:
                continue
            rows.append({"from": hex(ref.frm), "type": ref.type,
                         "caller": fmt_func(ref.frm)})
        out.append({"target": hex(va), "code_callers": rows})
        print(f"{hex(va)}: {len(rows)} code callers")
        for row in rows[:30]:
            print(f"   {row['from']} type={row['type']} caller={row['caller']}")
    (OUT_DIR / "b37_callers.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if any(row["code_callers"] for row in out) else 1


def cmd_search(args) -> int:
    """Search a byte pattern inside a VA range (defaults to executable .sdata)."""
    import ida_bytes
    import ida_idaapi

    pattern = bytes.fromhex(args.pattern[2:] if args.pattern.lower().startswith("0x")
                            else args.pattern)
    if args.range:
        low_text, high_text = args.range.split(":")
        low, high = parse_va(low_text), parse_va(high_text)
    else:
        low, high = 0x140001000, 0x14557f000
    hits = []
    ea = ida_bytes.find_bytes(pattern, low, range_end=high)
    while ea != ida_idaapi.BADADDR:
        hits.append({"ea": hex(ea), "function": fmt_func(ea)})
        ea = ida_bytes.find_bytes(pattern, ea + 1, range_end=high)
        if len(hits) >= args.limit:
            break
    print(f"{len(hits)} hits for {pattern.hex()} in {hex(low)}..{hex(high)}")
    for hit in hits[:40]:
        print("  ", hit["ea"], hit["function"])
    (OUT_DIR / f"b37_search_{pattern.hex()}.json").write_text(
        json.dumps(hits, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if hits else 1


def cmd_scan_calls(args) -> int:
    """Direct call/lea scan over the executable segment for a VA target list."""
    import ida_bytes
    import ida_funcs

    targets = [parse_va(text) for text in args.targets.split(",")]
    low, high = (parse_va(*args.range.split(":")) if args.range
                 else (0x140001000, 0x14557f000))
    found: dict[int, list[dict[str, object]]] = {t: [] for t in targets}
    ea = low
    while ea < high - 5:
        op = ida_bytes.get_byte(ea)
        if op == 0xE8 or op == 0xE9:
            rel = ida_bytes.get_dword(ea + 1)
            if rel >= 0x80000000:
                rel -= 0x100000000
            dest = ea + 5 + rel
            if dest in found:
                found[dest].append({"from": hex(ea), "kind": "call" if op == 0xE8 else "jmp",
                                    "function": fmt_func(ea)})
            ea += 5
            continue
        ea += 1
    for target, rows in found.items():
        print(f"{hex(target)}: {len(rows)} direct references")
        for row in rows[:12]:
            print("   ", row)
    (OUT_DIR / "b37_scan_calls.json").write_text(
        json.dumps({hex(k): v for k, v in found.items()}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    return 0 if any(found.values()) else 1


def cmd_strings(args) -> int:
    """List workspace-relevant strings and their xrefs from the IDB."""
    import idautils

    keywords = [text.lower() for text in args.keywords.split(",")]
    strings = idautils.Strings()
    strings.setup()
    hits = []
    for item in strings:
        text = str(item)
        low = text.lower()
        if not any(key in low for key in keywords):
            continue
        refs = [{"from": hex(ref.frm), "function": fmt_func(ref.frm)}
                for ref in idautils.XrefsTo(item.ea)]
        hits.append({"va": hex(item.ea), "text": text[:240], "xrefs": refs[:40]})
    print(f"{len(hits)} strings matched; {sum(1 for h in hits if h['xrefs'])} have xrefs")
    for hit in hits[:60]:
        print(f"  {hit['va']} xrefs={len(hit['xrefs'])} {hit['text'][:90]!r}")
    (OUT_DIR / "b37_strings.json").write_text(
        json.dumps(hits, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if hits else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only IDA queries for the save-load chain")
    parser.add_argument("--db", type=Path, default=ROOT / "ida" / "fm.i64",
                        help="existing IDA database (opened read-only, never saved)")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("decompile", help="decompile functions at the given VAs")
    p.add_argument("vas", nargs="+")
    p.set_defaults(func=cmd_decompile)
    p = sub.add_parser("xrefs", help="list all xrefs to the given VAs")
    p.add_argument("vas", nargs="+")
    p.set_defaults(func=cmd_xrefs)
    p = sub.add_parser("callers", help="list code call/jump sites to the given VAs")
    p.add_argument("vas", nargs="+")
    p.set_defaults(func=cmd_callers)
    p = sub.add_parser("search", help="search a hex byte pattern in a VA range")
    p.add_argument("pattern")
    p.add_argument("--range", help="LOW:HIGH VAs (default executable .sdata)")
    p.add_argument("--limit", type=int, default=400)
    p.set_defaults(func=cmd_search)
    p = sub.add_parser("scan-calls", help="scan direct call/jmp rel32 to target VAs")
    p.add_argument("--targets", required=True, help="comma-separated VAs")
    p.add_argument("--range", help="LOW:HIGH VAs (default executable .sdata)")
    p.set_defaults(func=cmd_scan_calls)
    p = sub.add_parser("strings", help="list matched strings and their xrefs")
    p.add_argument("--keywords", required=True, help="comma-separated substrings")
    p.set_defaults(func=cmd_strings)
    args = parser.parse_args()

    started = time.time()
    if not args.db.exists():
        print(f"error: database not found: {args.db}", file=sys.stderr)
        return 2
    idapro = open_db(args.db)
    try:
        rc = args.func(args)
    finally:
        idapro.close_database(False)  # never save: ida/ stays read-only
    print(f"done in {time.time() - started:.1f}s")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
