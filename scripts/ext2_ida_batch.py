#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext2_ida_batch - IDA 9.4 idalib batch decompilation of all FM27 db:: table slots.

Opens the ta<redacted>private work copy ``scratch/ext2_l3_semantics/fm27_editor_work.i64``
(copied from the read-only ``fm27_editor.i64`` by the caller / --prepare) and
decompiles, for every db:: vtable in ``vtables.json`` (ext2_census output):

  - slot[2]  get_property
  - slot[3]  set_property
  - slot[5]  register_properties
  - slot[19] read_server
  - slot[20] read_client
  - slot[21] write_db
plus 1-hop / 2-hop callees of thin slot wrappers (<= --hop-lines lines).

Slot VAs are de-duplicated across vtables (shared base-class implementations
decompile once).  Output (``--outdir`` default ``scratch/ext2_l3_semantics/out``):

  ``ida/vtable_index.json``  per-vtable slot map + per-function info
  ``ida/funcs/<start:x>.c``  Hex-Rays pseudocode

Usage
-----
    py -V:3.12 -I -B scripts/ext2_ida_batch.py --prepare      # copy i64 only
    py -V:3.12 -I -B scripts/ext2_ida_batch.py --selftest
    py -V:3.12 -I -B scripts/ext2_ida_batch.py --run
    py -V:3.12 -I -B scripts/ext2_ida_batch.py --run --limit 5

Exit codes: 0 = ok, 1 = partial misses, 2 = bad usage/fatal.
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as _cfg  # noqa: E402

import argparse
import json
import re
import shutil
import struct
import sys
import time
import traceback
from pathlib import Path

SCHEMA_VERSION = 1

ROOT = _cfg.ROOT
WORK_I64 = _cfg.SCRATCH_DIR / "ext2_l3_semantics" / "fm27_editor_work.i64"
SRC_I64 = Path(str(_cfg.SRC_EDITOR_I64))
VTABLES = _cfg.SCRATCH_DIR / "ext2_l3_semantics" / "out" / "vtables.json"
DEFAULT_OUT = _cfg.SCRATCH_DIR / "ext2_l3_semantics" / "out"

CORE_SLOTS = {
    2: "slot02_get_set_prop",      # FM27: unified 4CC property handler (get+set)
    3: "slot03_refresh",           # FM27: refresh derived data (FM24 set_prop slot)
    5: "slot05_reg_prop",
    17: "slot17_read_archive",     # FM27 main read-stream entry (W1-01: 78/79 tables)
    18: "slot18_read_alt",         # companion of 17 (server/29 and fallbacks)
    19: "slot19_read_server",      # kept for comparison + table server/29
    20: "slot20_read_client",
    21: "slot21_write",
}

# extra single functions to always decompile (factory + shared dispatch tail)
EXTRA_VAS = [0x1406FCAB0, 0x1406FE911]

IMAGE_BASE = 0x140000000
PE_PATH = Path(str(_cfg.EDITOR_EXE))


def load_pe_unwind(pe_path: Path):
    """VA->(start,end) unwind lookup from the raw PE (function recovery fallback)."""
    import pefile

    pe = pefile.PE(str(pe_path), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    raw = pe.__data__
    pd = None
    for d in pe.OPTIONAL_HEADER.DATA_DIRECTORY:
        if d.name == "IMAGE_DIRECTORY_ENTRY_EXCEPTION":
            pd = d
            break
    ranges = []
    if pd and pd.VirtualAddress:
        sec = None
        for s in pe.sections:
            if s.VirtualAddress <= pd.VirtualAddress < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
                sec = s
                break
        if sec is not None:
            fo = sec.PointerToRawData + (pd.VirtualAddress - sec.VirtualAddress)
            n = min(pd.Size, sec.SizeOfRawData - (fo - sec.PointerToRawData)) // 12
            for i in range(n):
                s0, e0, _ = struct.unpack_from("<III", raw, fo + i * 12)
                if e0 > s0:
                    ranges.append((base + s0, base + e0))
    ranges.sort()

    def owner(va: int):
        lo, hi = 0, len(ranges) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            s0, e0 = ranges[mid]
            if va < s0:
                hi = mid - 1
            elif va >= e0:
                lo = mid + 1
            else:
                return (s0, e0)
        return None

    return owner


def read_slots_from_pe(vtable_va: int, n: int = 24) -> list[int]:
    """Read vtable slots straight from the PE (i64 contents already match)."""
    import pefile

    pe = pefile.PE(str(PE_PATH), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    raw = pe.__data__
    for s in pe.sections:
        if s.VirtualAddress <= vtable_va - base < s.VirtualAddress + s.SizeOfRawData:
            fo = s.PointerToRawData + ((vtable_va - base) - s.VirtualAddress)
            vals = struct.unpack_from(f"<{n}Q", raw, fo)
            out = []
            for v in vals:
                if base <= v < base + 0x4000000:
                    out.append(v)
                else:
                    break
            return out
    return []


def resolve_thunk_fn(pe_reader, va: int) -> tuple[int, str | None]:
    """Follow leading jmp/setup+jmp thunks into the implementation function."""
    import capstone

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    pe, va2fo = pe_reader
    cur = va
    note = None
    for _ in range(4):
        fo = va2fo(cur)
        if fo is None:
            break
        code = pe.__data__[fo:fo + 24]
        insns = list(md.disasm(code, cur))
        if not insns:
            break
        if insns[0].mnemonic == "jmp" and insns[0].op_str.startswith("0x"):
            tgt = int(insns[0].op_str, 16)
            note = f"jmp:{hex(cur)}->{hex(tgt)}"
            cur = tgt
            continue
        if (len(insns) >= 2 and insns[0].mnemonic in ("mov", "xor", "lea")
                and insns[1].mnemonic == "jmp" and insns[1].op_str.startswith("0x")):
            tgt = int(insns[1].op_str, 16)
            note = f"setup+jmp({insns[0].mnemonic}):{hex(cur)}->{hex(tgt)}"
            cur = tgt
            continue
        break
    return cur, note


def extract_4ccs(text: str) -> list[str]:
    """ASCII 4CC integer constants in Hex-Rays pseudocode."""
    found = set()
    for m in re.finditer(r"\b0x([0-9A-Fa-f]{8})\b", text):
        val = int(m.group(1), 16)
        b = struct.pack(">I", val)
        if all(32 <= c <= 126 for c in b) and any(65 <= c <= 90 or 97 <= c <= 122 for c in b):
            found.add(b.decode("ascii"))
    for m in re.finditer(r"\bcase\s+(\d{9,10})\b|==\s*(\d{9,10})\b", text):
        s = m.group(1) or m.group(2)
        val = int(s)
        if 0x20202020 <= val <= 0x7E7E7E7E:
            b = struct.pack(">I", val)
            if all(32 <= c <= 126 for c in b) and any(65 <= c <= 90 or 97 <= c <= 122 for c in b):
                found.add(b.decode("ascii"))
    return sorted(found)


def extract_callees(text: str) -> list[int]:
    vas, seen = [], set()
    for m in re.finditer(r"\b(?:sub|unk|loc|nullsub)_([0-9A-Fa-f]{9,12})\b", text):
        va = int(m.group(1), 16)
        if IMAGE_BASE <= va < IMAGE_BASE + 0x4000000 and va not in seen:
            seen.add(va)
            vas.append(va)
    return vas


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Batch decompile FM27 db:: vtable slots via idalib.")
    ap.add_argument("--prepare", action="store_true", help="copy the read-only i64 to the work copy and exit")
    ap.add_argument("--vas-file", type=Path, default=None,
                    help="JSON {\"vas\": [\"0x...\"]}: decompile exactly these VAs (gap-fill mode)")
    ap.add_argument("--vtables", type=Path, default=VTABLES)
    ap.add_argument("--i64", type=Path, default=WORK_I64)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT / "ida")
    ap.add_argument("--limit", type=int, default=0, help="only first N vtables (debug)")
    ap.add_argument("--hop-lines", type=int, default=35, help="wrapper size threshold for 1/2-hop decompilation")
    ap.add_argument("--max-callees", type=int, default=6, help="hops followed per wrapper")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.prepare:
        if not SRC_I64.is_file():
            print(f"FATAL missing {SRC_I64}")
            return 2
        args.i64.parent.mkdir(parents=True, exist_ok=True)
        if args.i64.exists() and args.i64.stat().st_size == SRC_I64.stat().st_size:
            print(f"work copy already present: {args.i64}")
            return 0
        print(f"copying {SRC_I64} -> {args.i64}")
        shutil.copy2(SRC_I64, args.i64)
        return 0

    if args.selftest:
        ok = True
        if not args.vtables.is_file():
            print(f"FAIL missing {args.vtables} (run scripts/ext2_census.py --run first)")
            ok = False
        else:
            vts = json.loads(args.vtables.read_text(encoding="utf-8"))["vtables"]
            print(f"vtables={len(vts)}")
            if len(vts) < 200:
                print("FAIL implausible vtable count")
                ok = False
        if not args.i64.is_file():
            print(f"FAIL missing work copy {args.i64} (run --prepare)")
            ok = False
        else:
            print(f"work i64 = {args.i64} ({args.i64.stat().st_size} bytes)")
        if not Path(str(_cfg.IDA_LIB_DIR)).is_dir():
            print(f"FAIL missing idalib { _cfg.IDA_LIB_DIR}")
            ok = False
        print("SELFTEST", "PASS" if ok else "FAIL")
        return 0 if ok else 1

    out = args.out
    funcs_dir = out / "funcs"
    funcs_dir.mkdir(parents=True, exist_ok=True)

    gapfill = args.vas_file is not None
    if gapfill:
        vas = [int(v, 16) for v in json.loads(args.vas_file.read_text(encoding="utf-8"))["vas"]]
        vtables = []
        uniq = {va: ["gapfill"] for va in vas}
        print(f"gap-fill mode: {len(uniq)} VAs", flush=True)
    else:
        vt_doc = json.loads(args.vtables.read_text(encoding="utf-8"))
        vtables = vt_doc["vtables"]
        if args.limit > 0:
            vtables = vtables[: args.limit]
        # unique core-slot VAs across all vtables
        uniq: dict[int, list[str]] = {}
        for e in vtables:
            slots = [int(s, 16) for s in e["slots"]]
            for idx, sname in CORE_SLOTS.items():
                if idx < len(slots):
                    uniq.setdefault(slots[idx], []).append(f"{e['class']}:{sname}")
        print(f"vtables={len(vtables)} unique core-slot VAs={len(uniq)}", flush=True)

    sys.path.insert(0, str(_cfg.IDA_LIB_DIR))
    import idapro  # noqa: E402
    import ida_auto  # noqa: E402
    import ida_funcs  # noqa: E402
    import ida_hexrays  # noqa: E402
    import ida_name  # noqa: E402

    t0 = time.time()
    if not args.i64.exists():
        print(f"FATAL missing work i64 {args.i64}; run --prepare")
        return 2
    print(f"opening {args.i64} ...", flush=True)
    rc = idapro.open_database(str(args.i64), False)
    print(f"open_database rc={rc} elapsed={time.time()-t0:.1f}s", flush=True)
    if rc:
        return 2
    ida_auto.enable_auto(False)
    hr = ida_hexrays.init_hexrays_plugin()
    print(f"hexrays={hr}", flush=True)
    if not hr:
        idapro.close_database(False)
        return 2

    owner = load_pe_unwind(PE_PATH)

    misses: list[dict] = []
    cache: dict[int, dict] = {}

    def ensure_func(va: int) -> int | None:
        f = ida_funcs.get_func(va)
        if f is not None:
            return f.start_ea
        rec = owner(va)
        if rec is None:
            return None
        start, end = rec
        ea = start
        while ea < end:
            ea += ida_ua.create_insn(ea) or 1
        ida_funcs.add_func(start, end)
        ida_auto.enable_auto(True)
        ida_auto.plan_and_wait(start, end)
        ida_auto.enable_auto(False)
        f = ida_funcs.get_func(va)
        return f.start_ea if f else None

    import ida_ua  # noqa: E402

    def decompile_va(va: int, tag: str) -> dict:
        if va in cache:
            return cache[va]
        start = ensure_func(va)
        if start is None:
            misses.append({"va": hex(va), "tag": tag, "why": "no function/unwind record"})
            return {"va": hex(va), "ok": False}
        if start in cache:
            cache[va] = cache[start]
            return cache[start]
        name = ida_name.get_name(start) or f"sub_{start:x}"
        info = {
            "va": hex(va), "func_start": hex(start), "name": name,
            "ok": False, "lines": 0, "bytes": 0, "fourccs": [], "callees": [],
            "file": f"funcs/{start:x}.c",
        }
        try:
            cf = ida_hexrays.decompile(start, flags=ida_hexrays.DECOMP_NO_WAIT)
            if cf is None:
                cf = ida_hexrays.decompile(start)
            if cf is not None:
                text = str(cf)
                (funcs_dir / f"{start:x}.c").write_text(text, encoding="utf-8")
                info.update(ok=True, lines=text.count("\n") + 1, bytes=len(text),
                            fourccs=extract_4ccs(text),
                            callees=[hex(c) for c in extract_callees(text) if c != start])
            else:
                misses.append({"va": hex(va), "tag": tag, "why": "decompile None"})
        except Exception as exc:
            misses.append({"va": hex(va), "tag": tag, "why": str(exc)[:300]})
            try:
                (funcs_dir / f"{start:x}.err.txt").write_text(traceback.format_exc(), encoding="utf-8")
            except OSError:
                pass
        cache[start] = info
        cache[va] = info
        return info

    # pass 1: all unique core slots (skipped in gap-fill mode)
    wrapper_callees: list[tuple[int, str]] = []
    if not gapfill:
        for i, (va, users) in enumerate(sorted(uniq.items())):
            impl, note = resolve_thunk_fn(load_pe_vreader(), va)
            info = decompile_va(impl, f"slot_{va:x}")
            if note:
                info = dict(info)
                info["thunk"] = note
            if info.get("ok") and info["lines"] <= args.hop_lines and info.get("callees"):
                for c in info["callees"][: args.max_callees]:
                    wrapper_callees.append((int(c, 16), f"{va:x}_hop1"))
            if (i + 1) % 100 == 0:
                print(f"  pass1 {i+1}/{len(uniq)} ok={sum(1 for x in cache.values() if x.get('ok'))} "
                      f"elapsed={time.time()-t0:.0f}s", flush=True)

    # pass 2: 1-hop / 2-hop (full mode only)
    seen_hop = set()
    frontier = wrapper_callees
    for depth in (1, 2):
        nxt = []
        for c_va, tag in frontier:
            impl, _note = resolve_thunk_fn(load_pe_vreader(), c_va)
            if impl in seen_hop or impl in cache:
                continue
            seen_hop.add(impl)
            info = decompile_va(impl, tag)
            if depth == 1 and info.get("ok") and info["lines"] <= args.hop_lines and info.get("callees"):
                for c in info["callees"][: args.max_callees]:
                    nxt.append((int(c, 16), f"{tag}_hop2"))
        frontier = nxt
        print(f"  hop{depth}: processed={len(seen_hop)} elapsed={time.time()-t0:.0f}s", flush=True)

    # extra functions (factory, shared tail)
    for va in EXTRA_VAS:
        decompile_va(va, "extra")

    idapro.close_database(False)

    # build per-vtable index (full mode) or merge into existing index (gap-fill)
    if gapfill:
        prev = json.loads((out / "vtable_index.json").read_text(encoding="utf-8"))
        index_tables = prev.get("tables") or []
        for rec in index_tables:
            for sname, core in rec.get("core", {}).items():
                impl = core.get("func_start")
                if impl and int(impl, 16) in cache:
                    rec2 = dict(cache[int(impl, 16)])
                    rec2["slot_va"] = core.get("slot_va", core.get("va"))
                    if core.get("thunk"):
                        rec2["thunk"] = core["thunk"]
                    rec["core"][sname] = rec2
    else:
        index_tables = []
        for e in vtables:
            slots = [int(s, 16) for s in e["slots"]]
            core = {}
            for idx, sname in CORE_SLOTS.items():
                if idx < len(slots):
                    impl, note = resolve_thunk_fn(load_pe_vreader(), slots[idx])
                    rec = cache.get(impl) or cache.get(slots[idx])
                    if rec is None:
                        core[sname] = {"va": hex(slots[idx]), "ok": False, "why": "not decompiled"}
                    else:
                        rec2 = dict(rec)
                        rec2["slot_va"] = hex(slots[idx])
                        if note:
                            rec2["thunk"] = note
                        core[sname] = rec2
            index_tables.append({
                "vtable_va": e["vtable_va"], "class": e["class"], "core": core,
                "slot_count": len(slots),
            })

    ok_funcs = sum(1 for v in cache.values() if v.get("ok") and v["va"] == v["func_start"])
    summary = {
        "status": "complete" if not misses else "partial",
        "elapsed_sec": round(time.time() - t0, 1),
        "vtables": len(vtables),
        "unique_slot_vas": len(uniq),
        "functions_decompiled": ok_funcs,
        "misses_count": len(misses),
        "misses": misses[:100],
        "tables": index_tables,
    }
    (out / "vtable_index.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False),
                                           encoding="utf-8")
    print(f"DONE {summary['elapsed_sec']}s funcs={ok_funcs} misses={len(misses)} -> {out/'vtable_index.json'}",
          flush=True)
    return 0 if not misses else 1


_VREADER = None


def load_pe_vreader():
    """(pe, va2fo) pair cached for thunk resolution."""
    global _VREADER
    if _VREADER is None:
        import pefile

        pe = pefile.PE(str(PE_PATH), fast_load=True)
        base = pe.OPTIONAL_HEADER.ImageBase
        secs = [(s.VirtualAddress, s.SizeOfRawData, s.PointerToRawData) for s in pe.sections]

        def va2fo(va: int):
            rva = va - base
            for vs, sz, fo in secs:
                if vs <= rva < vs + sz:
                    return fo + (rva - vs)
            return None

        _VREADER = (pe, va2fo)
    return _VREADER


if __name__ == "__main__":
    sys.exit(main())
