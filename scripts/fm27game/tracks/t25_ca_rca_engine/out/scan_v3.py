#!/usr/bin/env python3
"""T25 v3: GK-row-signature scan for a position x attribute weight matrix.

No value-range constraint.  We look for a 54-wide window (an attribute row) whose
non-zero support sits almost entirely on the goalkeeper attributes and is exactly
zero on the outfield-only attributes.  Then we try to extend it to a full
[14|15|16] x [stride] matrix and check the striker row too.

Two layouts are covered:
  A) row-major  : attribute row = contiguous 54 bytes (stride 1), positions = rows
  B) col-major  : attribute row = every R-th byte (stride R), positions = columns
"""
from __future__ import annotations

import json
import mmap
import struct
import sys
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")

ATTR = {
    0x0F: "Crossing", 0x10: "Dribbling", 0x11: "Finishing", 0x12: "Heading",
    0x13: "Long Shots", 0x14: "Marking", 0x15: "Movement", 0x16: "Passing",
    0x17: "Penalty Taking", 0x18: "Tackling", 0x19: "Vision", 0x1A: "Handling",
    0x1B: "Aerial Reach", 0x1C: "Command Of Area", 0x1D: "Communication",
    0x1E: "Kicking", 0x1F: "Throwing", 0x20: "Anticipation", 0x21: "Decisions",
    0x22: "One On Ones", 0x23: "Positioning", 0x24: "Reflexes",
    0x25: "First Touch", 0x26: "Technique", 0x27: "?27", 0x28: "?28",
    0x29: "Flair", 0x2A: "Corners", 0x2B: "Team Work", 0x2C: "Work Rate",
    0x2D: "Long Throws", 0x2E: "GK Eccentricity", 0x2F: "Rushing Out",
    0x30: "Tendency To Punch", 0x31: "Acceleration", 0x32: "Free Kicks",
    0x33: "Strength", 0x34: "Stamina", 0x35: "Pace", 0x36: "Jumping Reach",
    0x37: "Leadership", 0x38: "Dirtiness", 0x39: "Balance", 0x3A: "Bravery",
    0x3B: "Consistency", 0x3C: "Aggression", 0x3D: "Agility",
    0x3E: "Important Matches", 0x3F: "Injury Proneness", 0x40: "Versatility",
    0x41: "Natural Fitness", 0x42: "?42", 0x43: "Composure", 0x44: "Concentration",
}
NAMES = [ATTR[i] for i in range(0x0F, 0x45)]
IDX = {n: i for i, n in enumerate(NAMES)}

GK_KEY = sorted(IDX[n] for n in (
    "Handling", "Aerial Reach", "Command Of Area", "Communication", "Kicking",
    "Throwing", "One On Ones", "Positioning", "Reflexes", "GK Eccentricity",
    "Rushing Out", "Tendency To Punch", "Anticipation", "Decisions", "Composure",
    "Concentration", "Agility", "Jumping Reach"))
GK_ZERO = sorted(IDX[n] for n in (
    "Crossing", "Dribbling", "Finishing", "Long Shots", "Marking", "Movement",
    "Passing", "Penalty Taking", "Tackling", "Vision", "First Touch", "Technique",
    "Flair", "Corners", "Long Throws", "Free Kicks"))
GK_ONLY = sorted(IDX[n] for n in (
    "Handling", "Aerial Reach", "Command Of Area", "Communication", "Kicking",
    "Throwing", "One On Ones", "Reflexes", "GK Eccentricity", "Rushing Out",
    "Tendency To Punch"))
ST_KEY = sorted(IDX[n] for n in (
    "Finishing", "Movement", "Pace", "Acceleration", "Composure", "Anticipation",
    "First Touch", "Technique", "Heading", "Dribbling"))

W = 54
GK_KEY_A = np.array(GK_KEY)
GK_ZERO_A = np.array(GK_ZERO)
GK_ONLY_A = np.array(GK_ONLY)
ST_KEY_A = np.array(ST_KEY)


def gk_mask_scan(arr: np.ndarray, chunk=1 << 20):
    """Return offsets i where arr[i:i+54] looks like a GK weight row."""
    n = len(arr)
    if n < W:
        return np.zeros(0, dtype=np.int64)
    out = []
    a = arr.astype(np.int32, copy=False)
    for s in range(0, n - W + 1, chunk):
        e = min(n - W + 1, s + chunk)
        win = sliding_window_view(a[s:e + W - 1], W)      # (e-s, W)
        nz = (win != 0)
        cnt = nz.sum(axis=1)
        gz = (win[:, GK_ZERO_A] != 0).any(axis=1)
        gk = win[:, GK_KEY_A].astype(np.int64).sum(axis=1)
        gko = win[:, GK_ONLY_A].astype(np.int64).sum(axis=1)
        tot = win.astype(np.int64).sum(axis=1)
        ok = (cnt >= 6) & (cnt <= 30) & (~gz) & (tot > 0) & (gk * 100 >= 50 * tot)
        idx = np.nonzero(ok)[0]
        if len(idx):
            out.append(idx + s)
    return np.concatenate(out) if out else np.zeros(0, dtype=np.int64)


def verify_table(buf: np.ndarray, start: int, stride: int, nrows: int,
                 layout: str, secname: str, va: int):
    """buf[start + r*stride : +54] for r in 0..nrows-1 (row-major) or
       buf[start + c*stride ...] transposed (col-major)."""
    rows = []
    for r in range(nrows):
        o = start + r * stride
        if o + W > len(buf):
            return None
        rows.append(buf[o:o + W].astype(np.int64))
    rows = np.array(rows)
    nnz = (rows != 0).sum(axis=1)
    if nnz.min() < 4 or nnz.max() > 32:
        return None
    if not (8 <= nnz[0] <= 26):
        return None
    gk = rows[0]
    if (gk[GK_ZERO_A] != 0).any():
        return None
    tot = gk.sum()
    if tot <= 0 or gk[GK_KEY_A].sum() * 100 < 50 * tot:
        return None
    st = rows[-1]
    sttot = st.sum()
    st_key = st[ST_KEY_A].sum() / max(1, sttot)
    st_gkonly = st[GK_ONLY_A].sum() / max(1, sttot)
    return {
        "sec": secname, "rva": hex(va + start), "layout": layout,
        "stride": stride, "nrows": nrows, "ncols": W,
        "nnz_per_row": nnz.tolist(),
        "gk_key_frac": round(float(gk[GK_KEY_A].sum() / tot), 3),
        "gk_only_frac": round(float(gk[GK_ONLY_A].sum() / tot), 3),
        "st_key_frac": round(float(st_key), 3),
        "st_gkonly_frac": round(float(st_gkonly), 3),
        "row_sums": rows.sum(axis=1).tolist(),
        "values": rows.tolist(),
        "max": int(rows.max()), "min": int(rows.min()),
    }


def scan_section(mm, sec, results, strides_row, rows_list, strides_col):
    va, rp, rsz = sec["va"], sec["rp"], sec["rsz"]
    if rsz < 4096:
        return
    buf = np.frombuffer(mm, dtype=np.uint8, count=rsz, offset=rp)
    # ---- A) row-major --------------------------------------------------
    hits = gk_mask_scan(buf)
    print(f"  [{sec['name']}] row-major GK-row hits: {len(hits)}", flush=True)
    for i in hits:
        for stride in strides_row:
            for nrows in rows_list:
                if i + (nrows - 1) * stride + W > rsz:
                    continue
                t = verify_table(buf, int(i), stride, nrows, "row-major", sec["name"], va)
                if t:
                    results.append(t)
    # ---- B) col-major (attribute along stride R) -----------------------
    for R in strides_col:
        for r in range(R):
            col = buf[r::R]
            h = gk_mask_scan(col)
            for k in h:
                start = r + int(k) * R
                t = verify_table(buf, start, R, W, "col-major", sec["name"], va)
                if t is None:
                    # for col-major we need to check 'rows' = attributes
                    pass
                else:
                    results.append(t)


def scan_section_col(mm, sec, results, strides_col):
    """col-major: attribute index = row, position = column, stride = npositions."""
    va, rp, rsz = sec["va"], sec["rp"], sec["rsz"]
    buf = np.frombuffer(mm, dtype=np.uint8, count=rsz, offset=rp)
    for R in strides_col:
        for r in range(R):
            col = buf[r::R]
            hits = gk_mask_scan(col)
            for k in hits:
                start = r + int(k) * R
                if start + (W - 1) * R + R > rsz:
                    continue
                rows = np.array([buf[start + a * R: start + a * R + R] for a in range(W)],
                                dtype=np.int64)   # W x R  (attr x position)
                pos0 = rows[:, 0]
                if (pos0[GK_ZERO_A] != 0).any():
                    continue
                tot = pos0.sum()
                if tot <= 0 or pos0[GK_KEY_A].sum() * 100 < 50 * tot:
                    continue
                nnz = (rows != 0).sum(axis=0)
                if nnz.min() < 4 or nnz.max() > 32:
                    continue
                st = rows[:, -1]
                results.append({
                    "sec": sec["name"], "rva": hex(va + start), "layout": "col-major",
                    "stride": R, "nrows": W, "ncols": R,
                    "nnz_per_row": nnz.tolist(),
                    "gk_key_frac": round(float(pos0[GK_KEY_A].sum() / tot), 3),
                    "st_key_frac": round(float(st[ST_KEY_A].sum() / max(1, st.sum())), 3),
                    "st_gkonly_frac": round(float(st[GK_ONLY_A].sum() / max(1, st.sum())), 3),
                    "values": rows.tolist(),
                    "max": int(rows.max()), "min": int(rows.min()),
                })


def main():
    f = open(DLL, "rb")
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    results = []
    try:
        e = struct.unpack_from("<I", mm, 0x3C)[0]
        nsec = struct.unpack_from("<H", mm, e + 6)[0]
        optsz = struct.unpack_from("<H", mm, e + 20)[0]
        sh = e + 24 + optsz
        secs = []
        for i in range(nsec):
            o = sh + i * 40
            name = mm[o:o + 8].rstrip(b"\0").decode("latin1")
            vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
            secs.append(dict(name=name, va=va, rp=rp, rsz=rsz))
        strides_row = [54, 55, 56, 60, 64, 68, 69, 70, 72, 80, 96, 100, 104, 108, 112, 128]
        rows_list = [14, 15, 16, 18, 20]
        strides_col = [14, 15, 16]
        for sec in secs:
            if sec["name"] in (".sdata", ".rsrc", ".idata", ".xcode") or sec["rsz"] < 4096:
                continue
            print(f"--- {sec['name']} rsz=0x{sec['rsz']:X} ---", flush=True)
            scan_section(mm, sec, results, strides_row, rows_list, [])
            scan_section_col(mm, sec, results, strides_col)
            print(f"    total: {len(results)}", flush=True)
        print(f"\nTOTAL tables: {len(results)}")
        results.sort(key=lambda r: (-r["gk_key_frac"], r["rva"]))
        for r in results[:60]:
            print(f"  {r['rva']:>12s} {r['sec']:8s} {r['layout']:10s} "
                  f"[{r['nrows']}][{r['ncols']}] stride={r['stride']} "
                  f"gk_key={r['gk_key_frac']} st_key={r['st_key_frac']} "
                  f"min={r['min']} max={r['max']} nnz={r['nnz_per_row'][:16]}")
        Path(__file__).with_name("scan_v3_results.json").write_text(
            json.dumps(results[:200], indent=1), encoding="utf-8")
    finally:
        del results
        import gc
        gc.collect()
        try:
            mm.close()
        except BufferError:
            pass
        f.close()


if __name__ == "__main__":
    main()
