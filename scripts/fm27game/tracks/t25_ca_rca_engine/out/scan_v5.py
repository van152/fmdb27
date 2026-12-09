#!/usr/bin/env python3
"""scan_v5.py -- fast correlation-based detector for per-position attribute
weight / mask tables in FM27 game_plugin.dll.

Idea
----
Any [R][54] (or [54][R], or any stride) table of per-position attribute weights
or per-position attribute masks must contain a GOALKEEPER row.  A goalkeeper
row is characterised by:
  * ZERO on every purely-outfield attribute  (set O)
  * NONZERO on most goalkeeper attributes    (set G)

Instead of sliding a 54-wide window and scoring it, we build two 1-D
correlations over a boolean "nonzero" image of the whole section:

    A[i] = #{ o in O : byte[i+o] != 0 }     ("outfield violation count")
    B[i] = #{ g in G : byte[i+g] != 0 }     ("goalkeeper hit count")

A goalkeeper row that starts at element index i satisfies A[i]==0, B[i]>=MIN_G.
This is stride-agnostic: we find *all* GK-row start positions and then look for
strided families of them.

Runs over every element type (u8/i8/u16/i16/u32/i32/f32/f64) and every byte
alignment.  Pure static, file-only (no process access).
"""
from __future__ import annotations

import json
import mmap
import struct
import sys
import time
from pathlib import Path

import numpy as np

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")

# ---------------------------------------------------------------------------
# FM27 attribute ID space (from tracks/t21b_attr_space).  Index = id - 0x0F.
# ---------------------------------------------------------------------------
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
    0x41: "Natural Fitness", 0x42: "?42", 0x43: "Composure",
    0x44: "Concentration",
}
N = 54


def idx(aid):
    return aid - 0x0F


# goalkeeper-specific attributes (never relevant to an outfielder)
G_IDS = [0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x22, 0x23, 0x24,
         0x2E, 0x2F, 0x30, 0x36]
# attributes a goalkeeper would never be rated on
O_IDS = [0x0F, 0x10, 0x11, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19,
         0x25, 0x26, 0x29, 0x2A, 0x2D, 0x32, 0x38, 0x12]
G = [idx(a) for a in G_IDS]
O = [idx(a) for a in O_IDS]

MIN_G = 8          # GK row must hit at least this many GK attributes
MAX_O = 0          # ... and violate zero outfield-only attributes

TYPES = [("u8", "u1", 1), ("i8", "i1", 1),
         ("u16", "<u2", 2), ("i16", "<i2", 2),
         ("u32", "<u4", 4), ("i32", "<i4", 4),
         ("f32", "<f4", 4), ("f64", "<f8", 8)]

STRIDES = [54, 55, 56, 60, 64, 68, 69, 70, 72, 80, 96, 100, 104, 108, 112, 128]
ROWS = [14, 15, 16, 17, 18, 20]


# ---------------------------------------------------------------------------
def sections(mm):
    e = struct.unpack_from("<I", mm, 0x3C)[0]
    nsec = struct.unpack_from("<H", mm, e + 6)[0]
    optsz = struct.unpack_from("<H", mm, e + 20)[0]
    sh = e + 24 + optsz
    out = []
    for i in range(nsec):
        o = sh + i * 40
        nm = mm[o:o + 8].rstrip(b"\0").decode("latin1")
        vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
        out.append((nm, va, rp, rsz))
    return out


def corr(nz, idxs):
    n = len(nz)
    acc = np.zeros(n, dtype=np.uint8)
    for o in idxs:
        m = n - o
        if m <= 0:
            continue
        np.add(acc[:m], nz[o:], out=acc[:m])
    return acc


def scan_section(name, va, rp, rsz, buf):
    hits = []
    for tname, dt, esz in TYPES:
        for align in range(esz):
            cnt = (rsz - align) // esz
            if cnt < N + 8:
                continue
            try:
                arr = np.frombuffer(buf, dtype=dt, offset=align, count=cnt)
            except Exception:
                continue
            nz = (arr != 0).astype(np.uint8, copy=False)
            if not nz.any():
                continue
            A = corr(nz, O)
            B = corr(nz, G)
            cand = np.nonzero((A <= MAX_O) & (B >= MIN_G))[0]
            if len(cand) == 0:
                continue
            cand = cand[cand + N <= cnt]
            for i in cand:
                i = int(i)
                rva = va + align + i * esz
                hits.append({"sec": name, "type": tname, "align": align,
                             "elem_index": i, "rva": rva,
                             "A": int(A[i]), "B": int(B[i])})
    return hits


def main():
    t0 = time.time()
    f = open(DLL, "rb")
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    secs = sections(mm)
    all_hits = []
    for nm, va, rp, rsz in secs:
        if rsz == 0:
            continue
        print(f"--- {nm} rsz=0x{rsz:X} ({time.time()-t0:.1f}s)", flush=True)
        buf = mm[rp:rp + rsz]
        h = scan_section(nm, va, rp, rsz, buf)
        print(f"    raw GK-row starts: {len(h)}", flush=True)
        all_hits.extend(h)

    print(f"\nTOTAL raw GK-row starts: {len(all_hits)}  ({time.time()-t0:.1f}s)")

    # ---- group into strided families ------------------------------------
    by = {}
    for h in all_hits:
        by.setdefault((h["sec"], h["type"], h["align"]), []).append(h)
    fams = []
    for key, hs in by.items():
        hs.sort(key=lambda x: x["elem_index"])
        pos = np.array([h["elem_index"] for h in hs], dtype=np.int64)
        for S in STRIDES:
            if len(pos) < 4:
                break
            mod = pos % S
            for m in np.unique(mod):
                sel = pos[mod == m]
                if len(sel) < 4:
                    continue
                d = np.diff(sel)
                # look for runs of consecutive multiples of S
                run = 1
                best = 1
                beststart = 0
                for j in range(len(d)):
                    if d[j] == S:
                        run += 1
                        if run > best:
                            best = run
                            beststart = j - run + 2
                    else:
                        run = 1
                if best >= 4:
                    s0 = int(sel[beststart])
                    fams.append({"sec": key[0], "type": key[1], "align": key[2],
                                 "stride": S, "start_elem": s0,
                                 "rva": int(key[2] and 0) or 0,
                                 "run": best,
                                 "rows": [int(x) for x in sel[beststart:beststart + best]]})
    # fix rva for families
    for fa in fams:
        va, rp, rsz = next((v, r, s) for (n, v, r, s) in secs if n == fa["sec"])
        esz = dict((t[0], t[2]) for t in TYPES)[fa["type"]]
        fa["rva"] = va + fa["align"] + fa["start_elem"] * esz
        fa["rva_hex"] = hex(fa["rva"])

    fams.sort(key=lambda x: (-x["run"], x["stride"]))
    print(f"\nFAMILIES: {len(fams)}")
    for fa in fams[:80]:
        print(f"  {fa['sec']:8s} {fa['type']:4s} align={fa['align']} stride={fa['stride']:3d} "
              f"run={fa['run']:2d} rva={fa['rva_hex']}")

    out = {"raw_hits": len(all_hits), "families": fams[:400],
           "gk_set": G, "outfield_set": O, "min_g": MIN_G, "max_o": MAX_O}
    Path("scan_v5_results.json").write_text(json.dumps(out, indent=1))
    print(f"\nwrote scan_v5_results.json  ({time.time()-t0:.1f}s)")
    del all_hits, fams
    import gc
    gc.collect()
    try:
        mm.close()
    except BufferError:
        pass
    f.close()


if __name__ == "__main__":
    main()
