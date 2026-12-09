#!/usr/bin/env python3
"""Batch RIP-relative xref for many target RVAs (all code sections)."""
import json, sys
import numpy as np
from t25_xref2 import Tool, CODE_SECTIONS

def main():
    targets = [int(a, 0) for a in sys.argv[1:] if not a.startswith("--")]
    t = Tool()
    secs = CODE_SECTIONS
    tgt = np.array(targets, dtype=np.int64)
    out = {hex(x): [] for x in targets}
    for name in secs:
        va, rp, rsz = t.SECTIONS[name]
        buf = t.mm[rp:rp + rsz]
        for align in range(4):
            cnt = (rsz - align) // 4
            if cnt <= 0: continue
            vals = np.frombuffer(buf, dtype="<i4", offset=align, count=cnt).astype(np.int64)
            idxs = np.arange(align, align + cnt * 4, 4, dtype=np.int64)
            res = vals + va + idxs + 4
            m = np.isin(res, tgt)
            for k in np.nonzero(m)[0]:
                off = int(idxs[k])
                if off < 1 or (buf[off - 1] & 0xC7) != 0x05: continue
                site = va + off - 2
                fn = t.find_func(site)
                out[hex(int(res[k]))].append({"sec": name, "site": hex(site),
                    "func": hex(fn[0]) if fn else None})
    for k, v in out.items():
        print(f"== {k}  ({len(v)} hits)")
        seen = set()
        for h in v:
            key = (h["sec"], h["site"])
            if key in seen: continue
            seen.add(key)
            print("   ", h["sec"], h["site"], "func", h["func"])
    t.close()

if __name__ == "__main__":
    main()
