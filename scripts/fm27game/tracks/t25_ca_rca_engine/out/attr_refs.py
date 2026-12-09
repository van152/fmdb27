#!/usr/bin/env python3
"""attr_refs.py -- find functions that reference many distinct player-attribute
object offsets (0x15F..0x194) or the position-proficiency block (0x150..0x15E).

A per-position scoring routine must touch either the whole attribute array or
the position-proficiency array.  Grouping RIP-relative / ModRM displacement
sites by .pdata function and counting *distinct* attribute offsets is a strong
filter for the consuming code.

Pure static (mmap over the DLL file).  No process access.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict

import numpy as np

from t25_xref2 import Tool, CODE_SECTIONS

LO, HI = 0x150, 0x195          # inclusive-exclusive range of object offsets
TARGETS = np.arange(LO, HI, dtype=np.int64)


def main():
    t = Tool()
    per_func = defaultdict(lambda: defaultdict(int))   # func -> offset -> count
    per_func_sec = {}
    loose_sites = []
    for name in CODE_SECTIONS:
        if name not in t.secs:
            continue
        va, rp, rsz = t.SECTIONS[name]
        buf = t.mm[rp:rp + rsz]
        for align in range(4):
            cnt = (rsz - align) // 4
            if cnt <= 0:
                continue
            vals = np.frombuffer(buf, dtype="<i4", offset=align, count=cnt).astype(np.int64)
            idxs = np.arange(align, align + cnt * 4, 4, dtype=np.int64)
            m = np.nonzero((vals >= LO) & (vals < HI))[0]
            for k in m:
                off = int(idxs[k])
                if off < 1 or (buf[off - 1] & 0xC7) != 0x05:
                    continue
                site = va + off - 2
                fn = t.find_func(site)
                key = fn[0] if fn else None
                per_func[key][int(vals[k])] += 1
                per_func_sec[key] = name
                loose_sites.append((name, site, int(vals[k]), key))
    rows = []
    for fn, d in per_func.items():
        attrs = {o for o in d if o >= 0x15F}
        pos = {o for o in d if o < 0x15F}
        rows.append({"func": hex(fn) if fn else None,
                     "sec": per_func_sec[fn],
                     "distinct_attr_offsets": len(attrs),
                     "distinct_pos_offsets": len(pos),
                     "total_sites": sum(d.values()),
                     "offsets": sorted(d)})
    rows.sort(key=lambda r: (-r["distinct_attr_offsets"], -r["distinct_pos_offsets"]))
    print(f"functions touching 0x150..0x194: {len(rows)}")
    for r in rows[:60]:
        print(f"  {str(r['func']):>12s} {r['sec']:7s} attr={r['distinct_attr_offsets']:3d} "
              f"pos={r['distinct_pos_offsets']:2d} sites={r['total_sites']:4d}  "
              f"offs={r['offsets'][:20]}")
    json.dump(rows, open("attr_refs.json", "w"), indent=1)
    print("\nwrote attr_refs.json")
    t.close()


if __name__ == "__main__":
    main()
