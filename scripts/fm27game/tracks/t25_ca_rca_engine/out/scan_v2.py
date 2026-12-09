#!/usr/bin/env python3
"""T25 v2: gap-based vectorised scan for per-position attribute weight tables.

Scans every section of FM27 game_plugin.dll (pure static, mmap + numpy).
For each element type we build a boolean "plausible value" mask, then find
maximal runs (gaps) of consecutive plausible elements, and inside every gap
slide a window of each candidate length, scoring it.

Strong discriminator implemented: GK-row signature.
"""
from __future__ import annotations

import json
import mmap
import struct
import sys
from pathlib import Path

import numpy as np

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")

# ---- attribute id -> index (attr_id - 0x0F), from T21B verified table ------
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
NAMES = [ATTR[i] for i in range(0x0F, 0x45)]        # 54 names
IDX = {n: i for i, n in enumerate(NAMES)}

GK_KEY = [IDX[n] for n in ("Handling", "Aerial Reach", "Command Of Area",
                           "Communication", "Kicking", "Throwing", "One On Ones",
                           "Positioning", "Reflexes", "GK Eccentricity",
                           "Rushing Out", "Tendency To Punch", "Anticipation",
                           "Decisions", "Composure", "Concentration", "Agility",
                           "Jumping Reach")]
GK_ZERO = [IDX[n] for n in ("Crossing", "Dribbling", "Finishing", "Long Shots",
                            "Marking", "Movement", "Passing", "Penalty Taking",
                            "Tackling", "Vision", "First Touch", "Technique",
                            "Flair", "Corners", "Long Throws", "Free Kicks")]
ST_KEY = [IDX[n] for n in ("Finishing", "Movement", "Pace", "Acceleration",
                           "Composure", "Anticipation", "First Touch",
                           "Technique", "Heading", "Dribbling")]
GK_ONLY = [IDX[n] for n in ("Handling", "Aerial Reach", "Command Of Area",
                            "Communication", "Kicking", "Throwing", "One On Ones",
                            "Reflexes", "GK Eccentricity", "Rushing Out",
                            "Tendency To Punch")]

COUNTS = sorted(set(
    [54, 56, 64, 68, 69, 70, 72, 80, 96, 100, 14, 15, 16, 18, 20, 26, 28, 32, 40]
    + [14 * 54, 15 * 54, 54 * 14, 54 * 15, 14 * 56, 56 * 14, 14 * 64, 64 * 14,
       15 * 56, 15 * 64, 14 * 68, 15 * 68, 14 * 69, 15 * 69, 14 * 72, 15 * 72,
       14 * 80, 15 * 80, 16 * 54, 54 * 16, 20 * 54, 54 * 20, 26 * 14, 26 * 15,
       28 * 14, 28 * 15, 14 * 26, 15 * 26, 14 * 28, 15 * 28, 18 * 54, 54 * 18,
       14 * 96, 15 * 96, 14 * 100, 15 * 100]))

MAX_WINDOWS_PER_GAP = 4000


def load_sections(mm):
    e = struct.unpack_from("<I", mm, 0x3C)[0]
    nsec = struct.unpack_from("<H", mm, e + 6)[0]
    optsz = struct.unpack_from("<H", mm, e + 20)[0]
    sh = e + 24 + optsz
    out = []
    for i in range(nsec):
        o = sh + i * 40
        name = mm[o:o + 8].rstrip(b"\0").decode("latin1")
        vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
        ch = struct.unpack_from("<I", mm, o + 36)[0]
        out.append(dict(name=name, va=va, rp=rp, rsz=rsz, chars=ch))
    return out


def gaps(valid: np.ndarray):
    """Return list of (start, length) maximal runs of True in valid."""
    v = valid.astype(np.int8)
    d = np.diff(np.concatenate(([0], v, [0])))
    st = np.nonzero(d == 1)[0]
    en = np.nonzero(d == -1)[0]
    return st, en - st


def score_window(w: np.ndarray, n: int):
    """Return (score, info) for a candidate window."""
    info = {}
    s = 0.0
    nnz = int((w != 0).sum())
    frac = nnz / n
    info["nnz"] = nnz
    info["nnz_frac"] = round(frac, 4)
    uniq = int(len(np.unique(w)))
    info["uniq"] = uniq
    if uniq < 4:
        return -1.0, info
    if uniq >= 8:
        s += 1.0
    for rows, cols in ((15, 54), (14, 54), (54, 15), (54, 14),
                       (15, 56), (14, 56), (56, 15), (56, 14),
                       (15, 64), (14, 64), (64, 15), (64, 14)):
        if rows * cols != n:
            continue
        m = w.astype(np.float64).reshape(rows, cols)
        # row-major interpretation: gk = first row ; col-major: gk = first column
        for tag, gkrow, strow in (("row", m[0], m[rows - 1]),
                                  ("col", m[:, 0], m[:, cols - 1])):
            gk = np.asarray(gkrow, dtype=np.float64)
            st = np.asarray(strow, dtype=np.float64)
            if len(gk) != 54:
                continue
            tot = gk.sum()
            if tot <= 0:
                continue
            key = gk[GK_KEY].sum() / tot
            zero = gk[GK_ZERO].sum() / tot
            gko = gk[GK_ONLY].sum() / tot
            stkey = st[ST_KEY].sum() / max(1e-12, st.sum())
            stgk = st[GK_ONLY].sum() / max(1e-12, st.sum())
            info[f"{tag}[{rows}][{cols}]_gk_key"] = round(float(key), 3)
            info[f"{tag}[{rows}][{cols}]_gk_zero"] = round(float(zero), 3)
            info[f"{tag}[{rows}][{cols}]_gk_only"] = round(float(gko), 3)
            info[f"{tag}[{rows}][{cols}]_st_key"] = round(float(stkey), 3)
            info[f"{tag}[{rows}][{cols}]_st_gkonly"] = round(float(stgk), 3)
            if key > 0.6 and zero < 0.06:
                s += 6.0
                info["GK_SIG"] = f"{tag}[{rows}][{cols}]"
            elif key > 0.45 and zero < 0.12:
                s += 3.0
                info["gk_partial"] = f"{tag}[{rows}][{cols}]"
            if stkey > 0.5 and stgk < 0.05:
                s += 4.0
                info["ST_SIG"] = f"{tag}[{rows}][{cols}]"
    if 0.10 <= frac <= 0.45:
        s += 2.0
    elif frac < 0.10:
        s += 0.5
    return s, info


def scan_section(mm, sec, dtype, lo, hi, require_zero_ok=True,
                 fmask=False, out=None, topk=60):
    va, rp, rsz = sec["va"], sec["rp"], sec["rsz"]
    esz = np.dtype(dtype).itemsize
    if rsz < 4096:
        return out
    buf = np.frombuffer(mm, dtype=np.uint8, count=rsz, offset=rp)
    results = out if out is not None else []
    for align in range(esz):
        cnt = (rsz - align) // esz
        if cnt < 64:
            continue
        arr = np.frombuffer(buf, dtype=dtype, offset=align, count=cnt)
        if fmask:
            ok = np.isfinite(arr) & ((arr == 0) | ((np.abs(arr) >= lo) &
                                                    (np.abs(arr) <= hi)))
        else:
            ok = (arr >= lo) & (arr <= hi)
        st, ln = gaps(ok)
        big = np.nonzero(ln >= 54)[0]
        if len(big) == 0:
            continue
        for gi in big:
            g0, gl = int(st[gi]), int(ln[gi])
            seg = arr[g0:g0 + gl]
            nz = (seg != 0).astype(np.int64)
            cs = np.concatenate(([0], np.cumsum(nz)))
            for n in COUNTS:
                if n > gl:
                    continue
                nwin = gl - n + 1
                offs = np.arange(nwin)
                if nwin > MAX_WINDOWS_PER_GAP:
                    offs = offs[:: max(1, nwin // MAX_WINDOWS_PER_GAP)]
                nnz = cs[offs + n] - cs[offs]
                frac = nnz / n
                cand = offs[(frac >= 0.06) & (frac <= 0.55)]
                if len(cand) == 0:
                    continue
                # score all candidates but keep only the best few
                best = []
                for o in cand:
                    w = seg[o:o + n]
                    sc, info = score_window(w, n)
                    if sc <= 0:
                        continue
                    best.append((sc, o, info))
                if not best:
                    continue
                best.sort(key=lambda x: -x[0])
                for sc, o, info in best[:3]:
                    results.append({
                        "sec": sec["name"], "dtype": str(dtype),
                        "rva": hex(va + align + (g0 + o) * esz),
                        "n": n, "score": round(sc, 2), "info": info,
                        "values": seg[o:o + n].tolist(),
                        "gap_rva": hex(va + align + g0 * esz),
                        "gap_len": gl,
                    })
    return results


def main():
    f = open(DLL, "rb")
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    results = []
    try:
        secs = load_sections(mm)
        skip = {".sdata", ".rsrc", ".idata"}   # .sdata is all-zero, .idata is .reloc
        for sec in secs:
            if sec["name"] in skip or sec["rsz"] < 4096:
                continue
            print(f"--- {sec['name']} rsz=0x{sec['rsz']:X} ---", flush=True)
            scan_section(mm, sec, "<f4", 0.001, 100.0, fmask=True, out=results)
            scan_section(mm, sec, "<f8", 0.001, 100.0, fmask=True, out=results)
            scan_section(mm, sec, "u1", 0, 20, out=results)
            scan_section(mm, sec, "i1", -8, 20, out=results)
            scan_section(mm, sec, "<u2", 0, 500, out=results)
            scan_section(mm, sec, "<i2", -8, 500, out=results)
            scan_section(mm, sec, "<i4", 0, 100000, out=results)
            print(f"    running total candidates: {len(results)}", flush=True)
        results.sort(key=lambda x: -x["score"])
        print(f"\nTOTAL candidates: {len(results)}")
        strong = [r for r in results if r["score"] >= 6.0]
        print(f"strong (score>=6): {len(strong)}")
        for r in results[:80]:
            print(f"  {r['rva']:>12s} {r['sec']:8s} {r['dtype']:>8s} n={r['n']:5d} "
                  f"score={r['score']:5.1f} {json.dumps(r['info'])[:220]}")
        Path(__file__).with_name("scan_v2_results.json").write_text(
            json.dumps(results[:600], indent=1), encoding="utf-8")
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
