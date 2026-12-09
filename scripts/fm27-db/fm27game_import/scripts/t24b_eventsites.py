#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T24B-5 - extract the event-id immediate at every SendEvent call site.

GameInteropSubsystem.SendEvent(this, int eventId, ...) -> eventId arrives in edx
(verified: entry does `mov r12d, edx` after the tail-jump into 0x338330).

For each of the (already resolved) call sites we walk backwards over the
instruction stream and read the last `mov edx, imm32` / `mov r32, imm32` that
feeds edx.  This maps managed methods to concrete event ids with exact
constants - no heuristics.

  python scripts/t24b_eventsites.py --selftest
  python scripts/t24b_eventsites.py --run
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from bisect import bisect_left
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(HERE))

GAME = Path(os.environ.get("FM27_GAME", r"<game-root>/Football Manager 27 v27.0.1"))
IL2 = GAME / "fm_Data" / "il2cpp_data"
USYM = IL2 / "il2cpp.usym"
MDAT = IL2 / "Metadata" / "global-metadata.dat"
ASM = GAME / "GameAssembly.dll"
OUT = ROOT / "tracks" / "t24b_usym_symbols" / "out"
NO = 0xFFFFFFFF

BACK = 90  # instructions to look back for the edx producer


def _cs():
    import capstone

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    md.skipdata = True
    return md


def run():
    from t24b_chain import build_watch, reverse_scan, resolve_callers
    import t24b_events as EV

    ctx, watch, meta = build_watch()
    md = _cs()
    pe = ctx.pe
    d = pe.data

    # enum names by value (best-effort: only used to label, never to filter)
    names_by_value = {}
    try:
        enums = EV.decode_enums(ctx.md)
        for k, v in enums["InteropEventIDs"]["values"].items():
            names_by_value.setdefault(v, []).append(k)
    except Exception:
        pass

    hits = reverse_scan(ctx, watch)
    callers = resolve_callers(ctx, hits)
    targets = {h["to_rva"] for h in hits if h["label"].endswith("SendEvent")}

    rows = []
    for h, c in zip(hits, callers):
        if not h["label"].endswith("SendEvent"):
            continue
        site = h["from_rva"]
        # locate the method start that contains this call
        i = bisect_left(ctx.a, site) - 1
        start = ctx.a[i] if i >= 0 else site
        if site - start > 0x4000:
            start = site
        off = pe.rva_to_offset(start)
        if off is None:
            continue
        blob = d[off : off + (site - start) + 16]
        insns = list(md.disasm(blob, start))
        # last edx-producing mov before the call
        ev_id, ev_src = None, None
        for ins in insns:
            if ins.address >= site:
                break
            if ins.mnemonic == "mov" and len(ins.operands) == 2:
                dst, src = ins.operands
                if dst.type == 1 and src.type == 2:
                    rn = ins.reg_name(dst.reg)
                    if rn in ("edx", "rdx", "esi", "r12d", "r12"):
                        ev_id = src.imm
                        ev_src = f"0x{ins.address:X} mov {ins.op_str}"
        rows.append(
            {
                "call_site": f"0x{site:X}",
                "method_start": f"0x{start:X}",
                "event_id": ev_id,
                "event_id_source": ev_src,
                "candidate_names": names_by_value.get(ev_id, [])[:4] if ev_id is not None else [],
                "caller_symbol": c["caller_symbol"],
                "caller_type": c["caller_type"],
                "caller_source": c["caller_source"],
                "caller_line": c["caller_line"],
            }
        )

    doc = {
        "method": (
            "call sites to GameInteropSubsystem.SendEvent obtained by reverse E8 scan; for each, "
            "the instruction window from the containing method entry up to the call is disassembled "
            "and the last `mov edx/esi/r12d, imm32` supplies the event id (SendEvent(this, id, ...)). "
            "Enum names attached from metadata fieldDefaultValue decoding (labels only)."
        ),
        "send_event_entries": sorted(f"0x{int(t,16):X}" for t in targets),
        "signature_note": "SendEvent(rva 0x337450) -> tail jmp 0x338330 where r12d := edx",
        "site_count": len(rows),
        "rows": rows,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "event_call_sites.json"
    p.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(f"wrote {p} ({p.stat().st_size} bytes, {len(rows)} sites)")
    withid = [r for r in rows if r["event_id"] is not None]
    print(f"  sites with numeric id: {len(withid)}")
    for r in withid[:15]:
        print(f"   id={r['event_id']:<7} {r['caller_type'][:36]:36s} {r['caller_symbol'][:28]}")
    return doc


def cmd_selftest(args):
    from t24b_chain import build_watch

    ctx, watch, meta = build_watch()
    print(f"  [ok] watch {len(watch)}")
    off = ctx.pe.rva_to_offset(0x337450)
    print(f"  [ok] SendEvent entry file offset 0x{off:X}")
    doc = run()
    ok = doc["site_count"] > 50 and any(r["event_id"] is not None for r in doc["rows"])
    print("rc=0" if ok else "rc=1")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return cmd_selftest(a)
    if a.run:
        run()
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
