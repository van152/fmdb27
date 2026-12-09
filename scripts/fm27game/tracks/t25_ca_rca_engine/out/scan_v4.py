#!/usr/bin/env python3
"""T25 v4: strict GK-row-signature scan for a position x attribute weight matrix.

Signature required for the goalkeeper row (54 attribute slots, index = attr_id-0x0F):
  * 8..24 non-zero entries
  * exactly ZERO on all 16 outfield-only attributes (Crossing, Dribbling, Finishing,
    Long Shots, Marking, Movement, Passing, Penalty Taking, Tackling, Vision,
    First Touch, Technique, Flair, Corners, Long Throws, Free Kicks)
  * at least 9 of the 18 goalkeeper-relevant attributes non-zero
  * >= 70% of the row's total weight sits on the goalkeeper-relevant attributes
Then the surrounding rows are examined for a full [14|15|16] position matrix.

Element types tried: u8, i8, u16, i16, u32, i32, f32, f64 (all alignments).
Layouts tried: row-major (attribute row contiguous) and column-major
(attribute row = every R-th element, R in 14/15/16).
"""
from __future__ import annotations

import json
import mmap
import struct
import sys
from collections import defaultdict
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

TYPES = [("u8", "u1", 1), ("i8", "i1", 1), ("u16", "<u2", 2), ("i16", "<i2", 2),
         ("u32", "<u4", 4), ("i32", "<i4", 4), ("f32", "<f4", 4), ("f64", "<f8", 8)]


def gk_hits(arr: np.ndarray, chunk=1 << 19):
    """Offsets i where arr[i:i+54] is a goalkeeper weight row."""
    n = len(arr)
    if n < W:
        return np.zeros(0, dtype=np.int64)
    a = arr.astype(np.float64, copy=False)
    nzmask = (a != 0)
    out = []
    for s in range(0, n - W + 1, chunk):
        e = min(n - W + 1, s + chunk)
        win = sliding_window_view(a[s:e + W - 1], W)
        nzw = sliding_window_view(nzmask[s:e + W - 1], W)
        cnt = nzw.sum(axis=1)
        gz = nzw[:, GK_ZERO_A].any(axis=1)
        keycnt = nzw[:, GK_KEY_A].sum(axis=1)
        tot = win.sum(axis=1)
        gk = win[:, GK_KEY_A].sum(axis=1)
        ok = ((cnt >= 8) & (cnt <= 24) & (~gz) & (keycnt >= 9) &
              (tot > 0) & (np.abs(gk) >= 0.7 * np.abs(tot)))
        idx = np.nonzero(ok)[0]
        if len(idx):
            out.append(idx + s)
    return np.concatenate(out) if out else np.zeros(0, dtype=np.int64)


def row_stats(row):
    r = np.asarray(row, dtype=np.float64)
    nz = r != 0
    return dict(nnz=int(nz.sum()),
                gk_key=round(float(r[GK_KEY_A].sum() / (r.sum() if r.sum() else 1)), 3),
                gk_zero_nz=int(nz[GK_ZERO_A].sum()),
                st_key=round(float(r[ST_KEY_A].sum() / (r.sum() if r.sum() else 1)), 3),
                gk_only=round(float(r[GK_ONLY_A].sum() / (r.sum() if r.sum() else 1)), 3),
                total=float(r.sum()))


def extend(arr, start, stride, R, secname, va, tname, layout):
    """Try to build a full matrix around a GK row found at `start`."""
    best = None
    n = len(arr)
    for gkrow in range(R):
        base = start - gkrow * stride
        if base < 0 or base + (R - 1) * stride + W > n:
            continue
        rows = [arr[base + r * stride: base + r * stride + W] for r in range(R)]
        ok = True
        for r in rows:
            nz = int((np.asarray(r) != 0).sum())
            if nz < 4 or nz > 28:
                ok = False
                break
        if not ok:
            continue
        # require exactly one strong GK row and the last row to be ST-like
        gks = [row_stats(r)["gk_key"] for r in rows]
        gkz = [row_stats(r)["gk_zero_nz"] for r in rows]
        n_gk = sum(1 for k, z in zip(gks, gkz) if z == 0 and k >= 0.7)
        if n_gk < 1 or n_gk > 2:
            continue
        last = row_stats(rows[-1])
        if last["gk_only"] > 0.05:
            continue
        score = 0.0
        score += 3.0 if last["st_key"] >= 0.45 else 0.0
        score += 2.0 if row_stats(rows[gkrow])["gk_key"] >= 0.8 else 0.0
        nnz = [row_stats(r)["nnz"] for r in rows]
        if max(nnz) - min(nnz) <= 12:
            score += 1.0
        tot = [row_stats(r)["total"] for r in rows]
        if min(tot) > 0 and max(tot) / min(tot) < 3.0:
            score += 1.5
        cand = {
            "sec": secname, "rva": hex(va + base), "dtype": tname,
            "layout": layout, "stride": stride, "nrows": R, "ncols": W,
            "gk_row_index": gkrow, "score": score,
            "row_stats": [row_stats(r) for r in rows],
            "values": [np.asarray(r).tolist() for r in rows],
            "max": float(np.max([np.max(np.asarray(r)) for r in rows])),
            "min": float(np.min([np.min(np.asarray(r)) for r in rows])),
        }
        if best is None or cand["score"] > best["score"]:
            best = cand
    return best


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
        strides = [54, 55, 56, 60, 64, 68, 69, 70, 72, 80, 96, 100, 104, 108, 112, 128]
        Rlist = [14, 15, 16]
        for sec in secs:
            if sec["name"] in (".sdata", ".rsrc", ".idata", ".xcode") or sec["rsz"] < 4096:
                continue
            print(f"--- {sec['name']} rsz=0x{sec['rsz']:X} ---", flush=True)
            for tname, dt, esz in TYPES:
                for align in range(esz):
                    cnt = (sec["rsz"] - align) // esz
                    if cnt < W:
                        continue
                    arr = np.frombuffer(mm, dtype=dt, count=cnt,
                                        offset=sec["rp"] + align)
                    # ---- row-major -------------------------------------
                    h = gk_hits(arr)
                    if len(h):
                        print(f"   {tname} align{align} row-major gk hits={len(h)}", flush=True)
                    for i in h:
                        for S in strides:
                            for R in Rlist:
                                c = extend(arr, int(i), S, R, sec["name"],
                                           sec["va"] + align, tname, "row-major")
                                if c:
                                    c["rva"] = hex(sec["va"] + align + int(i) * esz
                                                   - c["gk_row_index"] * S * esz)
                                    c["elem_align"] = align
                                    c["elem_bytes"] = esz
                                    results.append(c)
                    # ---- col-major (attribute along stride R) ----------
                    for R in Rlist:
                        for r in range(R):
                            col = arr[r::R]
                            h2 = gk_hits(col)
                            if not len(h2):
                                continue
                            for k in h2:
                                base = r + int(k) * R
                                c = extend_col(arr, base, R, sec["name"],
                                               sec["va"] + align, tname)
                                if c:
                                    c["elem_align"] = align
                                    c["elem_bytes"] = esz
                                    results.append(c)
            print(f"    running total: {len(results)}", flush=True)
        print(f"\nTOTAL: {len(results)}")
        results.sort(key=lambda r: -r["score"])
        seen = set()
        for r in results:
            k = (r["rva"], r["dtype"], r["layout"])
            if k in seen:
                continue
            seen.add(k)
            print(f"  {r['rva']:>12s} {r['sec']:8s} {r['dtype']:>4s} {r['layout']:10s} "
                  f"[{r['nrows']}][{r['ncols']}] stride={r['stride']} gkrow={r['gk_row_index']} "
                  f"score={r['score']} max={r['max']}")
            if len(seen) > 80:
                break
        Path(__file__).with_name("scan_v4_results.json").write_text(
            json.dumps(results[:300], indent=1), encoding="utf-8")
    finally:
        del results
        import gc
        gc.collect()
        try:
            mm.close()
        except BufferError:
            pass
        f.close()


def extend_col(arr, base, R, secname, va, tname):
    n = len(arr)
    if base + (W - 1) * R + R > n:
        return None
    rows = [arr[base + a * R: base + a * R + R] for a in range(W)]   # attr x pos
    rows = np.array(rows)
    nnz = (rows != 0).sum(axis=0)
    if nnz.min() < 4 or nnz.max() > 28:
        return None
    pos0 = rows[:, 0]
    st = row_stats(np.concatenate([pos0, np.zeros(0)])) if False else None
    tot = pos0.sum()
    if tot == 0:
        return None
    if (pos0[GK_ZERO_A] != 0).any():
        return None
    if pos0[GK_KEY_A].sum() < 0.7 * tot:
        return None
    lastcol = rows[:, -1]
    ltot = lastcol.sum()
    stkey = lastcol[ST_KEY_A].sum() / (ltot if ltot else 1)
    gkonly = lastcol[GK_ONLY_A].sum() / (ltot if ltot else 1)
    if gkonly > 0.05:
        return None
    score = 0.0
    if stkey >= 0.45:
        score += 3.0
    if max(nnz) - min(nnz) <= 12:
        score += 1.0
    tots = rows.sum(axis=0)
    if tots.min() > 0 and tots.max() / tots.min() < 3.0:
        score += 1.5
    return {
        "sec": secname, "rva": hex(va + base), "dtype": tname,
        "layout": "col-major", "stride": R, "nrows": W, "ncols": R,
        "gk_row_index": 0, "score": score,
        "row_stats": [dict(nnz=int(v), total=float(t)) for v, t in zip(nnz, tots)],
        "values": rows.tolist(),
        "max": float(rows.max()), "min": float(rows.min()),
        "st_key_frac": float(stkey),
    }


if __name__ == "__main__":
    main()
