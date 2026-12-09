#!/usr/bin/env python3
"""T26 read-only live probe: validate CLUB_FINANCE offsets on fm.exe (PID 2436).

Safety: uses t25_live_broker.connect_fm -> Win32ProcessMemory(read_only=True).
No debugger, no breakpoints, no suspension, no writes, no bulk dump.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
FM27 = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(FM27 / "runtime" / "live_t25"))

from t25_live_broker import FileLock, connect_fm, LOCK_PATH  # noqa: E402

CLUB_VT = 0x4E3C1C8
FIN_FULL_VT = 0x4E52C38
FIN_BASE_VT = 0x4E52768
CLUB_ARRAY_RVA = 0x587BA70

F = {
    "uid": (0x0C, "<I"),
    "name_ptr": (0xC0, "<Q"),
    "nation_ptr": (0xE8, "<Q"),
    "info_ptr": (0x100, "<Q"),
    "finance_ptr": (0x150, "<Q"),
    "sponsor_list_ptr": (0x130, "<Q"),
}
FF = {
    "balance": (0x0C, "<i"),
    "transfer_budget": (0x7C4, "<i"),
    "next_seasons_transfer_budget": (0x7CC, "<i"),
    "total_wage_budget": (0x808, "<i"),
    "wage_budget": (0x814, "<i"),
    "next_seasons_wage_budget": (0x834, "<i"),
    "ticket_price": (0x864, "<f"),
    "corporate": (0x8AD, "<B"),  # build 26797085 override (profile)
    "corporate_layout": (0x8A9, "<B"),  # generic layout.toml value
}


def rd(mem, addr, fmt, off=0):
    b = mem.read_bytes(addr + off, struct.calcsize(fmt))
    if not b or len(b) != struct.calcsize(fmt):
        return None
    return struct.unpack(fmt, b)[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=2436)
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    with FileLock(LOCK_PATH):
        pid, mod, prof, mem = connect_fm(args.pid)
        try:
            base = mod.base
            beg = rd(mem, base + CLUB_ARRAY_RVA, "<Q")
            end = rd(mem, base + CLUB_ARRAY_RVA + 8, "<Q")
            n = (end - beg) // 8
            print(json.dumps({"pid": pid, "base": hex(base), "beg": hex(beg),
                              "end": hex(end), "clubs": n}, indent=2))
            recs = []
            used = 0
            for i in range(0, n, args.step):
                if len(recs) >= args.limit:
                    break
                cp = rd(mem, beg + i * 8, "<Q")
                if not cp or cp < 0x10000:
                    continue
                ch = mem.read_bytes(cp, 0x170)
                if not ch or len(ch) < 0x170:
                    continue
                cvt = struct.unpack_from("<Q", ch, 0)[0]
                cvt_rva = cvt - base if base <= cvt < base + mod.size else 0
                used += 1
                if cvt_rva != CLUB_VT:
                    continue
                fp = struct.unpack_from("<Q", ch, F["finance_ptr"][0])[0]
                rec = {"idx": i, "club_ptr": hex(cp), "club_vt": hex(cvt_rva),
                       "fin_ptr": hex(fp) if fp else None}
                if fp and 0x10000 <= fp < 0x00007FFFFFFFFFFF:
                    fh = mem.read_bytes(fp, 0x8C0)
                    if fh and len(fh) >= 0x8C0:
                        fvt = struct.unpack_from("<Q", fh, 0)[0]
                        fvt_rva = fvt - base if base <= fvt < base + mod.size else 0
                        rec["fin_vt"] = hex(fvt_rva)
                        rec["fin_class"] = {FIN_FULL_VT: "CLUB_FINANCE",
                                            FIN_BASE_VT: "CLUB_FINANCE_BASE"}.get(fvt_rva, "other")
                        for k, (o, fmt) in FF.items():
                            rec[k] = struct.unpack_from(fmt, fh, o)[0]
                        for k, (o, fmt) in F.items():
                            if k == "finance_ptr":
                                continue
                            rec[k] = struct.unpack_from(fmt, ch, o)[0]
                recs.append(rec)
            print("clubs_visited", used, "records", len(recs))
            print("fin_class", Counter(r.get("fin_class") for r in recs))
            for k in ("balance", "transfer_budget", "total_wage_budget", "wage_budget",
                      "next_seasons_transfer_budget", "next_seasons_wage_budget", "ticket_price",
                      "corporate", "corporate_layout"):
                vals = [r[k] for r in recs if k in r]
                if not vals:
                    continue
                vals_s = sorted(vals)
                print(f"{k}: n={len(vals)} min={vals_s[0]} p25={vals_s[len(vals)//4]} "
                      f"med={vals_s[len(vals)//2]} p75={vals_s[3*len(vals)//4]} max={vals_s[-1]}")
            for k in ("total_wage_budget", "wage_budget", "transfer_budget", "balance"):
                print(k, "first10", [r.get(k) for r in recs[:10]])
            if args.out:
                Path(args.out).write_text(json.dumps(recs, indent=1), encoding="utf-8")
        finally:
            mem.close()


if __name__ == "__main__":
    main()
