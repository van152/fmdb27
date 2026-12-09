#!/usr/bin/env python3
"""scan_v6.py -- two-sided role-signature detector.

A genuine [R][54] per-position attribute weight table must contain BOTH
  * a goalkeeper row   : zero on every outfield-only attribute, nonzero on most
                         goalkeeper attributes
  * at least one outfield row : zero on every goalkeeper-ONLY attribute
                         (handling, aerial reach, command of area, communication,
                          kicking, throwing, one-on-ones, reflexes, eccentricity,
                          rushing out, tendency to punch), nonzero on the
                          attacking / defensive core.

We locate all 54-element windows (any element type, any alignment, any stride)
satisfying either signature, then look for tables that contain both kinds of row
at a regular stride of 54..128 with 14..20 rows.

Pure static; mmap over the DLL file only.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from t25_xref2 import Tool

# --- attribute index space (index = attr_id - 0x0F) ------------------------
GK_ONLY = [0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x22, 0x24, 0x2E, 0x2F, 0x30]
GK_ALL = GK_ONLY + [0x23, 0x36, 0x20, 0x21, 0x43, 0x44, 0x3D, 0x3A, 0x39]
OUT_ONLY = [0x0F, 0x10, 0x11, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19,
            0x25, 0x26, 0x29, 0x2A, 0x2D, 0x32, 0x38, 0x12]
ATT_CORE = [0x11, 0x15, 0x35, 0x31, 0x25, 0x26, 0x20, 0x21, 0x19, 0x29,
            0x43, 0x36]
DEF_CORE = [0x14, 0x18, 0x12, 0x23, 0x33, 0x36, 0x20, 0x21, 0x43, 0x44,
            0x3A]

I_GK_ONLY = [a - 0x0F for a in GK_ONLY]
I_GK_ALL = [a - 0x0F for a in GK_ALL]
I_OUT_ONLY = [a - 0x0F for a in OUT_ONLY]
I_ATT = [a - 0x0F for a in ATT_CORE]
I_DEF = [a - 0x0F for a in DEF_CORE]

TYPES = [("u8", "u1", 1), ("i8", "i1", 1), ("u16", "<u2", 2), ("i16", "<i2", 2),
         ("u32", "<u4", 4), ("i32", "<i4", 4), ("f32", "<f4", 4), ("f64", "<f8", 8)]
STRIDES = [54, 55, 56, 60, 64, 68, 69, 70, 72, 80, 96, 100, 104, 108, 112, 128]


def corr(nz, idxs):
    n = len(nz)
    acc = np.zeros(n, dtype=np.uint8)
    for o in idxs:
        m = n - o
        if m > 0:
            np.add(acc[:m], nz[o:], out=acc[:m])
    return acc


def main():
    t0 = time.time()
    t = Tool()
    gk_rows = []    # (sec, type, align, elem_index, rva)
    of_rows = []
    for name in t.sec_order:
        s = t.secs[name]
        rsz = s["rsz"]
        if rsz < 128:
            continue
        va, rp = s["va"], s["rp"]
        buf = t.mm[rp:rp + rsz]
        print(f"--- {name} rsz=0x{rsz:X} ({time.time()-t0:.0f}s)", flush=True)
        for tname, dt, esz in TYPES:
            for align in range(esz):
                cnt = (rsz - align) // esz
                if cnt < 128:
                    continue
                arr = np.frombuffer(buf, dtype=dt, offset=align, count=cnt)
                nz = (arr != 0).astype(np.uint8)
                if not nz.any():
                    continue
                # goalkeeper row: zero on all outfield-only, >=8 nonzero GK attrs
                a_out = corr(nz, I_OUT_ONLY)
                b_gk = corr(nz, I_GK_ALL)
                m = np.nonzero((a_out == 0) & (b_gk >= 8))[0]
                m = m[m + 54 <= cnt]
                for i in m:
                    i = int(i)
                    gk_rows.append((name, tname, align, i, va + align + i * esz))
                # outfield row: zero on all GK-only attrs, >=6 nonzero core attrs
                z_gk = corr(nz, I_GK_ONLY)          # nonzero count among GK_ONLY
                n_att = corr(nz, I_ATT)
                n_def = corr(nz, I_DEF)
                m2 = np.nonzero((z_gk == 0) & ((n_att >= 6) | (n_def >= 6)))[0]
                m2 = m2[m2 + 54 <= cnt]
                for i in m2:
                    i = int(i)
                    of_rows.append((name, tname, align, i, va + align + i * esz))
        print(f"    gk={len(gk_rows)} outfield={len(of_rows)}", flush=True)

    print(f"\nTOTAL gk_rows={len(gk_rows)} outfield_rows={len(of_rows)} "
          f"({time.time()-t0:.0f}s)")

    # ---- look for tables containing both kinds of row --------------------
    tables = []
    by = {}
    for r in gk_rows:
        by.setdefault((r[0], r[1], r[2]), []).append(r)
    of_by = {}
    for r in of_rows:
        of_by.setdefault((r[0], r[1], r[2]), []).append(r)

    for key, gs in by.items():
        ofs = of_by.get(key, [])
        if not ofs:
            continue
        gpos = np.array([g[3] for g in gs], dtype=np.int64)
        opos = np.array([o[3] for o in ofs], dtype=np.int64)
        for S in STRIDES:
            gmod = gpos % S
            omod = opos % S
            for mod in np.unique(gmod):
                gg = gpos[gmod == mod]
                oo = opos[omod == mod]
                if len(gg) == 0 or len(oo) == 0:
                    continue
                for g in gg:
                    d = np.abs(oo - g)
                    hits = d[(d % S == 0) & (d > 0) & (d <= S * 20)]
                    if len(hits):
                        base = int(g - min(hits))
                        tables.append({"sec": key[0], "type": key[1],
                                       "align": key[2], "stride": S,
                                       "gk_index": int(g),
                                       "rva": hex(key[2] and 0 or 0),
                                       "partner_offsets": [int(h) for h in hits]})
    print(f"candidate tables: {len(tables)}")
    # fill rva
    secmap = {n: (s["va"], s["rsz"]) for n, s in t.secs.items()}
    eszmap = {x[0]: x[2] for x in TYPES}
    for tb in tables:
        va, rsz = secmap[tb["sec"]]
        tb["rva"] = hex(va + tb["align"] + tb["gk_index"] * eszmap[tb["type"]])
    tables.sort(key=lambda x: (x["stride"], x["rva"]))
    for tb in tables[:120]:
        print(f"  {tb['sec']:8s} {tb['type']:4s} al={tb['align']} S={tb['stride']:3d} "
              f"gk@{tb['rva']} partners={tb['partner_offsets'][:8]}")

    Path("scan_v6_results.json").write_text(json.dumps(
        {"gk_rows": [list(map(str, r)) for r in gk_rows[:5000]],
         "outfield_rows": [list(map(str, r)) for r in of_rows[:5000]],
         "tables": tables[:500]}, indent=1))
    print(f"\nwrote scan_v6_results.json ({time.time()-t0:.0f}s)")
    t.close()


if __name__ == "__main__":
    main()
