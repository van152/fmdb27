#!/usr/bin/env python3
"""attr_idx_refs.py -- find code that accesses the player attribute array with a
VARIABLE index, i.e.  movzx eax, byte ptr [base + index + 0x15F]

Such a site is the hallmark of a loop that walks the 54-attribute array (a
weighted-sum / matrix-index routine).  We look for disp32 == 0x150..0x194
preceded by a SIB byte whose preceding ModRM byte has mod=10, rm=100
(0x84 mask), and also the RIP-relative form for comparison.

Pure static; mmap over the DLL file only.
"""
from __future__ import annotations

import json
from collections import defaultdict

import numpy as np

from t25_xref2 import Tool, CODE_SECTIONS

LO, HI = 0x150, 0x195


def main():
    t = Tool()
    per_func = defaultdict(lambda: defaultdict(int))
    sec_of = {}
    sib_sites = []
    for name in CODE_SECTIONS:
        if name not in t.secs:
            continue
        va, rp, rsz = t.SECTIONS[name]
        buf = t.mm[rp:rp + rsz]
        for align in range(4):
            cnt = (rsz - align) // 4
            if cnt <= 2:
                continue
            vals = np.frombuffer(buf, dtype="<i4", offset=align, count=cnt).astype(np.int64)
            idxs = np.arange(align, align + cnt * 4, 4, dtype=np.int64)
            m = np.nonzero((vals >= LO) & (vals < HI))[0]
            for k in m:
                off = int(idxs[k])
                if off < 2:
                    continue
                b1 = buf[off - 1]
                b2 = buf[off - 2]
                rip = (b1 & 0xC7) == 0x05
                sib = (b2 & 0xC7) == 0x84          # mod=10 rm=100 -> SIB + disp32
                if not sib:
                    continue
                # SIB must actually use an index register (index != 100b)
                if (b1 & 0x38) == 0x20:
                    continue
                site = va + off - 3
                fn = t.find_func(site)
                key = fn[0] if fn else None
                per_func[key][int(vals[k])] += 1
                sec_of[key] = name
                sib_sites.append({"sec": name, "site": hex(site),
                                  "disp": int(vals[k]),
                                  "func": hex(fn[0]) if fn else None})
    rows = []
    for fn, d in per_func.items():
        rows.append({"func": hex(fn) if fn else None, "sec": sec_of[fn],
                     "distinct": len(d), "sites": sum(d.values()),
                     "offsets": sorted(d)})
    rows.sort(key=lambda r: (-r["sites"], -r["distinct"]))
    print(f"functions with INDEXED attribute access: {len(rows)}  "
          f"total sites {len(sib_sites)}")
    for r in rows[:50]:
        print(f"  {str(r['func']):>12s} {r['sec']:7s} distinct={r['distinct']:3d} "
              f"sites={r['sites']:4d} offs={r['offsets'][:16]}")
    json.dump({"rows": rows, "sites": sib_sites[:4000]},
              open("attr_idx_refs.json", "w"), indent=1)
    print("\nwrote attr_idx_refs.json")
    t.close()


if __name__ == "__main__":
    main()
