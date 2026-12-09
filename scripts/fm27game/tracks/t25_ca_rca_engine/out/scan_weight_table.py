#!/usr/bin/env python3
"""T25 - scale-free scan of game_plugin.dll for the per-position attribute weight table.

Signature used (no assumption about the absolute scale):
  * a run of R consecutive same-width cells (R in 54..64) whose window sums are
    all equal to within tol, repeated ROWS times at stride R
    -> matches  ROWS x R  (positions x attributes)
  * the transposed layout  R x ROWS  (window = ROWS, repeated R times)
  * element types: float32, float64, int8, int16, int32, uint8, uint16
All elements must be >= 0 and the row sum must be > 0.

Read-only mmap over the DLL; no fm.exe access.
"""
from __future__ import annotations

import json
import mmap
import struct
import sys
from pathlib import Path

import numpy as np

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
OUT = Path(__file__).resolve().parent

ROWS_SET = (14, 15, 16)
LEN_SET = (54, 55, 56, 60, 64)


def sections(mm):
    e = struct.unpack_from("<I", mm, 0x3C)[0]
    nsec = struct.unpack_from("<H", mm, e + 6)[0]
    optsz = struct.unpack_from("<H", mm, e + 20)[0]
    opt = e + 24
    sh = opt + optsz
    out = []
    for i in range(nsec):
        o = sh + i * 40
        name = mm[o:o + 8].rstrip(b"\0").decode("latin1")
        vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
        ch = struct.unpack_from("<I", mm, o + 36)[0]
        out.append(dict(name=name, va=va, vsz=vsz, rp=rp, rsz=rsz, ch=ch))
    return out


def rolling_sum(arr, w, chunk=1 << 22):
    """yield (start_index, sum_array) for rolling windows of width w"""
    n = len(arr)
    if n < w:
        return
    step = chunk
    for s in range(0, n - w + 1, step):
        e = min(n, s + step + w - 1)
        seg = arr[s:e].astype(np.float64)
        cs = np.concatenate(([0.0], np.cumsum(seg)))
        m = min(step, n - w + 1 - s)
        if m <= 0:
            break
        yield s, cs[w:w + m] - cs[:m]


def scan_array(arr, label, base_rva, hits, tol_rel=2e-3):
    n = len(arr)
    for w in LEN_SET:
        for s, S in rolling_sum(arr, w):
            # window sums must be positive and non-degenerate
            ok = (S > 1e-6) & np.isfinite(S)
            idx = np.nonzero(ok)[0]
            if idx.size == 0:
                continue
            for rows in ROWS_SET:
                need = (rows - 1) * w + 1
                if idx.size < need:
                    continue
                # candidate starts: every position, compare S[i] with S[i+j*w]
                for j in range(1, rows):
                    cand = idx[:-j * w]
                    if cand.size == 0:
                        break
                    a = S[cand]
                    b = S[cand + j * w]
                    m = np.abs(a - b) <= tol_rel * np.maximum(np.abs(a), 1e-9)
                    idx = cand[m]
                    if idx.size == 0:
                        break
                else:
                    if idx.size:
                        for i in idx[:40]:
                            start = s + int(i)
                            hits.append({
                                "section": label, "dtype": str(arr.dtype),
                                "cell_bytes": arr.dtype.itemsize,
                                "rva": hex(base_rva + start * arr.dtype.itemsize),
                                "rows": rows, "len": w,
                                "row_sum": float(S[int(i)]),
                                "first_row": [float(x) for x in arr[start:start + w]],
                            })


def main():
    f = open(DLL, "rb")
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    secs = sections(mm)
    hits = []
    dtypes = ["<f4", "<f8", "i1", "<i2", "<i4", "u1", "<u2"]
    for s in secs:
        if s["rsz"] < 4096 or s["name"] in (".tls$",):
            continue
        buf = mm[s["rp"]:s["rp"] + s["rsz"]]
        print(f"[{s['name']}] rsz=0x{s['rsz']:X}", flush=True)
        for dt in dtypes:
            sz = np.dtype(dt).itemsize
            for align in range(sz):
                n = (len(buf) - align) // sz
                if n < 64:
                    continue
                arr = np.frombuffer(buf, dtype=dt, offset=align, count=n)
                scan_array(arr, s["name"], s["va"] + align, hits)
        print(f"   hits so far: {len(hits)}", flush=True)

    # de-duplicate on (section, rva, rows, len)
    seen, uniq = set(), []
    for h in hits:
        k = (h["section"], h["rva"], h["rows"], h["len"], h["dtype"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(h)
    print(f"\nTOTAL unique candidates: {len(uniq)}")
    (OUT / "table_scan_hits.json").write_text(json.dumps(uniq, indent=1), encoding="utf-8")
    for h in uniq[:60]:
        nz = sum(1 for x in h["first_row"] if abs(x) > 1e-9)
        print(f"  {h['section']:8s} {h['dtype']:5s} rva={h['rva']} {h['rows']}x{h['len']} "
              f"sum={h['row_sum']:.6f} nnz_row0={nz}")
    mm.close()
    f.close()


if __name__ == "__main__":
    main()
