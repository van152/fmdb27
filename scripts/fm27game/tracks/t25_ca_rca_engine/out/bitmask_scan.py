#!/usr/bin/env python3
"""bitmask_scan.py -- look for per-position attribute bitmask arrays.

FM27's attribute-masking subsystem needs, per position, a bitmask over the 54
attribute slots.  54 bits fit in one u64.  We scan every section for runs of
R = 14..20 consecutive u64 (8-byte and 4-byte aligned) where

  * every value has (v >> 54) == 0
  * every value has popcount in [6, 45]
  * at least one entry is a "goalkeeper" mask : all 11 GK-only bits set and
    no outfield-only bit set
  * at least one entry is an "outfield" mask : no GK-only bit set and >= 8
    outfield-only bits set

Pure static; mmap over the DLL file only.
"""
from __future__ import annotations

import json
import time

import numpy as np

from t25_xref2 import Tool

GK_ONLY = [0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x22, 0x24, 0x2E, 0x2F, 0x30]
OUT_ONLY = [0x0F, 0x10, 0x11, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19,
            0x25, 0x26, 0x29, 0x2A, 0x2D, 0x32, 0x38, 0x12]
GK_MASK = sum(1 << (a - 0x0F) for a in GK_ONLY)
OUT_MASK = sum(1 << (a - 0x0F) for a in OUT_ONLY)
ROWS = [14, 15, 16, 17, 18, 20]


def popcount(a):
    try:
        return np.bitwise_count(a)
    except AttributeError:
        v = a.copy()
        v = v - ((v >> 1) & 0x5555555555555555)
        v = (v & 0x3333333333333333) + ((v >> 2) & 0x3333333333333333)
        v = (v + (v >> 4)) & 0x0F0F0F0F0F0F0F0F
        return ((v * 0x0101010101010101) >> 56) & 0xFF


def main():
    t0 = time.time()
    t = Tool()
    found = []
    for name in t.sec_order:
        s = t.secs[name]
        rsz = s["rsz"]
        if rsz < 8 * 20:
            continue
        va, rp = s["va"], s["rp"]
        buf = t.mm[rp:rp + rsz]
        for align in (0, 4):
            cnt = (rsz - align) // 8
            if cnt < 20:
                continue
            v = np.frombuffer(buf, dtype="<u8", offset=align, count=cnt)
            ok = (v >> np.uint64(54)) == 0
            if not ok.any():
                continue
            pc = popcount(v)
            good = ok & (pc >= 6) & (pc <= 45)
            # GK-like / outfield-like entry tests
            gk = ok & ((v & np.uint64(GK_MASK)) == np.uint64(GK_MASK)) & \
                 ((v & np.uint64(OUT_MASK)) == 0)
            of = ok & ((v & np.uint64(GK_MASK)) == 0) & \
                 (popcount(v & np.uint64(OUT_MASK)) >= 8)
            for R in ROWS:
                if cnt < R:
                    continue
                c = np.concatenate(([0], np.cumsum(good.astype(np.int32))))
                w = c[R:] - c[:-R]
                cand = np.nonzero(w == R)[0]
                if len(cand) == 0:
                    continue
                cg = np.concatenate(([0], np.cumsum(gk.astype(np.int32))))
                co = np.concatenate(([0], np.cumsum(of.astype(np.int32))))
                wg = cg[R:] - cg[:-R]
                wo = co[R:] - co[:-R]
                sel = cand[(wg[cand] >= 1) & (wo[cand] >= 1)]
                for i in sel:
                    i = int(i)
                    rva = va + align + i * 8
                    vals = [int(x) for x in v[i:i + R]]
                    found.append({"sec": name, "align": align, "rows": R,
                                  "rva": hex(rva),
                                  "values": [hex(x) for x in vals],
                                  "popcounts": [int(x) for x in pc[i:i + R]]})
        print(f"--- {name} done ({time.time()-t0:.0f}s) hits={len(found)}", flush=True)
    print(f"\nTOTAL bitmask candidates: {len(found)}")
    for f in found[:60]:
        print(f"  {f['sec']:8s} al={f['align']} R={f['rows']} rva={f['rva']} "
              f"pc={f['popcounts']}")
        print(f"      {f['values']}")
    json.dump(found, open("bitmask_scan.json", "w"), indent=1)
    print("\nwrote bitmask_scan.json")
    t.close()


if __name__ == "__main__":
    main()
