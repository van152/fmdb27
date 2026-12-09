#!/usr/bin/env python3
"""T25 static scan for per-position attribute weight tables in FM27 game_plugin.dll.

Pure static / file-only.  Uses numpy over mmap.  Never touches a live process.
"""
from __future__ import annotations

import json
import mmap
import struct
import sys
from pathlib import Path

import numpy as np

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")

# ---- PE section table (RVA / raw ptr / raw size) -----------------------------
SECTIONS = {
    ".xtext":  (0x00001000, 0x00000400, 0x04C35000),
    ".text":   (0x04C36000, 0x04C35400, 0x00BB2000),
    ".xdata":  (0x057E8000, 0x057E7400, 0x00082E00),
    ".sdata":  (0x058E2000, 0x0586A200, 0x001A9000),
    ".sxdata": (0x05A99000, 0x05A14400, 0x00052000),
    ".tls$":   (0x05AEB000, 0x05A66400, 0x12674E00),
}

# Candidate table element counts
COUNTS = [54, 56, 64, 14, 15, 16, 18, 20, 26, 28,
          756, 810, 784, 896, 864, 840, 728,
          14 * 56, 14 * 64, 15 * 56, 15 * 64, 14 * 26, 15 * 26,
          14 * 28, 15 * 28, 14 * 20, 15 * 20, 14 * 16, 15 * 16,
          54 * 16, 54 * 20]


def open_mm():
    f = open(DLL, "rb")
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    return f, mm


def sec_bytes(mm, name):
    va, rp, rsz = SECTIONS[name]
    return np.frombuffer(mm, dtype=np.uint8, count=rsz, offset=rp)


# ---------------------------------------------------------------------------
# 1. Debug field-name strings (raw + immediate reconstruction)
# ---------------------------------------------------------------------------
FIELD_NAMES = ["WeGK", "WeDL", "WeDR", "WeDC", "WWBL", "WWBR", "WDMC",
               "WeML", "WeMR", "WeMC", "WAML", "WAMR", "WAMC", "WeST"]


def scan_field_names(mm):
    out = {}
    for nm in FIELD_NAMES:
        raw = nm.encode("ascii")
        hits = []
        pos = 0
        while True:
            pos = mm.find(raw, pos)
            if pos < 0:
                break
            hits.append(pos)
            pos += 1
            if len(hits) > 40:
                break
        out[nm] = hits
    return out


# ---------------------------------------------------------------------------
# 2. Generic window scanner
# ---------------------------------------------------------------------------
def sliding_all(mask: np.ndarray, n: int) -> np.ndarray:
    """Return indices i such that mask[i:i+n] is all True."""
    if n <= 0 or n > len(mask):
        return np.zeros(0, dtype=np.int64)
    c = np.concatenate(([0], np.cumsum(mask.astype(np.int64))))
    sums = c[n:] - c[:-n]
    return np.nonzero(sums == n)[0]


def windows_too_dense(idx: np.ndarray, limit: int, gap: int) -> list[int]:
    """Thin out overlapping hits: keep only the first of each run."""
    keep = []
    last = -10 ** 9
    for i in idx:
        i = int(i)
        if i - last >= gap:
            keep.append(i)
            last = i
        if len(keep) >= limit:
            break
    return keep


# ---------------------------------------------------------------------------
# f32 / f64 scan
# ---------------------------------------------------------------------------
def scan_float(mm, name, dtype, lo, hi, counts, max_per_count=400):
    va, rp, rsz = SECTIONS[name]
    esz = np.dtype(dtype).itemsize
    buf = sec_bytes(mm, name)
    res = []
    for align in range(esz):
        cnt = (rsz - align) // esz
        if cnt < 64:
            continue
        arr = np.frombuffer(buf, dtype=dtype, offset=align, count=cnt)
        finite = np.isfinite(arr)
        rng = finite & (arr >= lo) & (arr <= hi)
        for n in counts:
            if n > cnt:
                continue
            idx = sliding_all(rng, n)
            if len(idx) == 0:
                continue
            starts = windows_too_dense(idx, max_per_count, n)
            for s in starts:
                w = arr[s:s + n]
                res.append({
                    "sec": name, "align": align, "elem_off": align + s * esz,
                    "rva": va + align + s * esz, "n": n, "dtype": str(dtype),
                    "min": float(w.min()), "max": float(w.max()),
                    "mean": float(w.mean()), "nnz": int((w != 0).sum()),
                    "values": w.tolist(),
                })
    return res


# ---------------------------------------------------------------------------
# integer scan
# ---------------------------------------------------------------------------
def scan_int(mm, name, dtype, lo, hi, counts, max_per_count=400):
    va, rp, rsz = SECTIONS[name]
    esz = np.dtype(dtype).itemsize
    buf = sec_bytes(mm, name)
    res = []
    for align in range(esz):
        cnt = (rsz - align) // esz
        if cnt < 64:
            continue
        arr = np.frombuffer(buf, dtype=dtype, offset=align, count=cnt)
        rng = (arr >= lo) & (arr <= hi)
        for n in counts:
            if n > cnt:
                continue
            idx = sliding_all(rng, n)
            if len(idx) == 0:
                continue
            starts = windows_too_dense(idx, max_per_count, n)
            for s in starts:
                w = arr[s:s + n]
                res.append({
                    "sec": name, "align": align, "elem_off": align + s * esz,
                    "rva": va + align + s * esz, "n": n, "dtype": str(dtype),
                    "min": int(w.min()), "max": int(w.max()),
                    "mean": float(w.mean()), "nnz": int((w != 0).sum()),
                    "values": w.tolist(),
                })
    return res


# ---------------------------------------------------------------------------
# Scoring / shape analysis
# ---------------------------------------------------------------------------
def shape_scores(vals, n):
    """Return dict of derived metrics for a candidate window."""
    v = np.asarray(vals, dtype=np.float64)
    out = {}
    for rows, cols in ((14, 54), (15, 54), (54, 14), (54, 15),
                       (14, 56), (56, 14), (14, 64), (64, 14),
                       (16, 54), (54, 16), (20, 54), (54, 20)):
        if rows * cols != n:
            continue
        m = v.reshape(rows, cols)
        rs = m.sum(axis=1)
        cs = m.sum(axis=0)
        out[f"[{rows}][{cols}]"] = {
            "row_sums": rs.tolist(),
            "col_sums": cs.tolist(),
            "row_sum_cv": float(rs.std() / (abs(rs.mean()) + 1e-12)),
            "row_nnz": (m != 0).sum(axis=1).tolist(),
            "row_nnz_min": int((m != 0).sum(axis=1).min()),
            "row_nnz_max": int((m != 0).sum(axis=1).max()),
        }
    out["nnz_frac"] = float((v != 0).sum() / max(1, len(v)))
    out["uniq"] = int(len(np.unique(v)))
    return out


def score_candidate(c):
    """Heuristic plausibility score."""
    v = np.asarray(c["values"], dtype=np.float64)
    n = c["n"]
    s = 0.0
    reasons = []
    nnz = (v != 0).sum()
    frac = nnz / max(1, n)
    # Sparsity signature: 8..16 of 54 nonzero per row => 0.15..0.30
    if 0.08 <= frac <= 0.40:
        s += 3.0
        reasons.append(f"sparse(nnz_frac={frac:.2f})")
    elif frac < 0.08:
        s += 1.0
        reasons.append(f"very sparse(nnz_frac={frac:.3f})")
    else:
        reasons.append(f"dense(nnz_frac={frac:.2f})")

    uniq = len(np.unique(v))
    if uniq >= 6:
        s += 2.0
        reasons.append(f"{uniq} distinct values")
    if c["dtype"] in ("float32", "float64"):
        # non-integer weights
        if np.all(np.abs(v - np.round(v)) > 1e-6):
            s += 1.5
            reasons.append("non-integral floats")
    sh = shape_scores(c["values"], n)
    for k, d in sh.items():
        if not isinstance(d, dict):
            continue
        if d["row_nnz_min"] >= 6 and d["row_nnz_max"] <= 24 and n >= 700:
            s += 4.0
            reasons.append(f"{k} row_nnz {d['row_nnz_min']}..{d['row_nnz_max']}")
        if d["row_sum_cv"] < 0.05 and n >= 700:
            s += 3.0
            reasons.append(f"{k} near-constant row sums (cv={d['row_sum_cv']:.3f})")
    c["score"] = s
    c["reasons"] = reasons
    c["shape"] = sh
    return c


def main():
    f, mm = open_mm()
    try:
        which = sys.argv[1] if len(sys.argv) > 1 else "all"
        out = {}
        if which in ("all", "names"):
            out["field_names_raw_offsets"] = scan_field_names(mm)
            print(json.dumps(out["field_names_raw_offsets"], indent=1))
        if which in ("all", "f32"):
            allc = []
            for sec in (".sdata", ".sxdata", ".xdata", ".text"):
                print(f"[f32] scanning {sec} ...", flush=True)
                allc += scan_float(mm, sec, "<f4", 0.0, 40.0, COUNTS)
            for c in allc:
                score_candidate(c)
            allc.sort(key=lambda x: -x["score"])
            print(f"[f32] {len(allc)} raw windows, top 40:")
            for c in allc[:40]:
                print(f"  rva=0x{c['rva']:08X} {c['sec']} n={c['n']} min={c['min']:.4g} "
                      f"max={c['max']:.4g} nnz={c['nnz']} score={c['score']:.1f} {c['reasons'][:4]}")
            out["f32"] = allc[:200]
        if which in ("all", "int"):
            allc = []
            for sec in (".sdata", ".sxdata", ".xdata", ".text"):
                print(f"[int] scanning {sec} ...", flush=True)
                allc += scan_int(mm, sec, "u1", 0, 20, COUNTS)
                allc += scan_int(mm, sec, "i1", -5, 20, COUNTS)
                allc += scan_int(mm, sec, "<u2", 0, 1000, COUNTS)
                allc += scan_int(mm, sec, "<i2", -5, 1000, COUNTS)
                allc += scan_int(mm, sec, "<i4", 0, 100000, COUNTS)
            for c in allc:
                score_candidate(c)
            allc.sort(key=lambda x: -x["score"])
            print(f"[int] {len(allc)} raw windows, top 40:")
            for c in allc[:40]:
                print(f"  rva=0x{c['rva']:08X} {c['sec']} {c['dtype']} n={c['n']} "
                      f"min={c['min']} max={c['max']} nnz={c['nnz']} score={c['score']:.1f} {c['reasons'][:4]}")
            out["int"] = allc[:200]
        Path(__file__).with_name("scan_raw_cache.json").write_text(
            json.dumps(out, default=str), encoding="utf-8")
    finally:
        mm.close()
        f.close()


if __name__ == "__main__":
    main()
