#!/usr/bin/env python3
"""scan_v7.py -- final generic [14..16] x 54 per-position attribute table scan.

Per section / element type / alignment we build correlation images over a
boolean "nonzero" map:

    A[i] = #{ outfield-only attributes nonzero in the 54-window at i }  (0..18)
    B[i] = #{ goalkeeper attributes nonzero }                            (0..20)
    Z[i] = #{ goalkeeper-ONLY attributes nonzero }                       (0..11)
    N[i] = total nonzero in the 54-window                                (0..54)

rowok = 5 <= N <= 35
gkrow = rowok & A <= 2 & B >= 8
ofrow = rowok & Z == 0

A table = R rows at stride S starting at i, all rowok, containing >= 1 gkrow
and >= 1 ofrow.  We enumerate from the (rare) gkrow positions and check the
R rows directly, which avoids any per-stride full-image cumsum.

Pure static; mmap over the DLL file only.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from t25_xref2 import Tool

GK_ONLY = [0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x22, 0x24, 0x2E, 0x2F, 0x30]
GK_ALL = GK_ONLY + [0x23, 0x36, 0x20, 0x21, 0x43, 0x44, 0x3D, 0x3A, 0x39]
OUT_ONLY = [0x0F, 0x10, 0x11, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19,
            0x25, 0x26, 0x29, 0x2A, 0x2D, 0x32, 0x38, 0x12]
I_GKO = [a - 0x0F for a in GK_ONLY]
I_GKA = [a - 0x0F for a in GK_ALL]
I_OUT = [a - 0x0F for a in OUT_ONLY]

TYPES = [("u8", "u1", 1), ("i8", "i1", 1), ("u16", "<u2", 2), ("i16", "<i2", 2),
         ("u32", "<u4", 4), ("i32", "<i4", 4), ("f32", "<f4", 4), ("f64", "<f8", 8)]
STRIDES = [54, 55, 56, 60, 64, 68, 69, 70, 72, 80, 96, 100, 104, 108, 112, 128]
ROWS = [14, 15, 16, 17, 18]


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
    cands = []
    for name in t.sec_order:
        s = t.secs[name]
        rsz = s["rsz"]
        if rsz < 54 * 16:
            continue
        va, rp = s["va"], s["rp"]
        buf = t.mm[rp:rp + rsz]
        for tname, dt, esz in TYPES:
            for align in range(esz):
                cnt = (rsz - align) // esz
                if cnt < 54 * 16:
                    continue
                arr = np.frombuffer(buf, dtype=dt, offset=align, count=cnt)
                nz = (arr != 0).astype(np.uint8)
                if not nz.any():
                    continue
                A = corr(nz, I_OUT)
                B = corr(nz, I_GKA)
                Z = corr(nz, I_GKO)
                cs = np.concatenate(([0], np.cumsum(nz, dtype=np.int32)))
                N = np.full(cnt, 255, dtype=np.int32)
                N[:cnt - 53] = cs[54:] - cs[:-54]
                rowok = (N >= 5) & (N <= 35)
                gk = rowok & (A <= 2) & (B >= 8)
                of = rowok & (Z == 0)
                gpos = np.nonzero(gk)[0]
                if len(gpos) == 0 or not of.any():
                    continue
                if len(gpos) > 200000:
                    gpos = gpos[::max(1, len(gpos) // 200000)]
                for S in STRIDES:
                    for R in ROWS:
                        need = (R - 1) * S
                        for g in gpos:
                            g = int(g)
                            # table may start up to (R-1) rows before g
                            for back in range(R):
                                st = g - back * S
                                if st < 0:
                                    break
                                idx = st + np.arange(R) * S
                                if idx[-1] + 54 > cnt:
                                    continue
                                if not rowok[idx].all():
                                    continue
                                if not of[idx].any():
                                    continue
                                cands.append({"sec": name, "type": tname,
                                              "align": align, "stride": S,
                                              "rows": R, "start": st,
                                              "rva": hex(va + align + st * esz)})
                del A, B, Z, N, cs, rowok, gk, of, nz, arr
        print(f"--- {name} ({time.time()-t0:.0f}s) cands={len(cands)}", flush=True)

    print(f"\nTOTAL raw candidates: {len(cands)}  ({time.time()-t0:.0f}s)")
    seen = set()
    uniq = []
    for c in cands:
        k = (c["sec"], c["type"], c["align"], c["stride"], c["rows"], c["rva"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(c)
    print(f"unique: {len(uniq)}")

    scored = []
    for c in uniq:
        s = t.secs[c["sec"]]
        esz = dict((x[0], x[2]) for x in TYPES)[c["type"]]
        dt = dict((x[0], x[1]) for x in TYPES)[c["type"]]
        off = s["rp"] + (int(c["rva"], 16) - s["va"])
        n = c["stride"] * c["rows"]
        try:
            a = np.frombuffer(t.mm, dtype=dt, count=n, offset=off)
        except Exception:
            continue
        rows = a.reshape(c["rows"], c["stride"])
        nnz = (rows != 0).sum(axis=1)
        u = len({tuple(r.tolist()) for r in rows})
        scored.append({**c, "nnz": nnz.tolist(), "uniq_rows": u,
                       "min": float(a.min()), "max": float(a.max()),
                       "row0": rows[0][:54].tolist(),
                       "row_gk": rows[int(np.argmax((rows != 0).sum(axis=1)))][:54].tolist()})
    scored.sort(key=lambda x: (-x["uniq_rows"], x["stride"], x["rva"]))
    print(f"\nscored: {len(scored)}")
    for c in scored[:60]:
        print(f"  {c['sec']:8s} {c['type']:4s} al={c['align']} S={c['stride']:3d} "
              f"R={c['rows']} rva={c['rva']} uniq={c['uniq_rows']} "
              f"min={c['min']:g} max={c['max']:g} nnz={c['nnz']}")
    Path("scan_v7_results.json").write_text(json.dumps(scored[:800], indent=1))
    print(f"\nwrote scan_v7_results.json ({time.time()-t0:.0f}s)")
    t.close()


if __name__ == "__main__":
    main()
