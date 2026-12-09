#!/usr/bin/env python3
"""Find direct call/jmp sites (E8/E9 rel32) targeting given RVAs."""
import sys
import numpy as np
from t25_xref2 import Tool, CODE_SECTIONS

def main():
    targets = [int(a, 0) for a in sys.argv[1:]]
    t = Tool()
    tgt = np.array(targets, dtype=np.int64)
    out = {hex(x): [] for x in targets}
    for name in CODE_SECTIONS:
        if name not in t.secs: continue
        va, rp, rsz = t.SECTIONS[name]
        buf = t.mm[rp:rp + rsz]
        for align in range(4):
            cnt = (rsz - align) // 4
            if cnt <= 0: continue
            vals = np.frombuffer(buf, dtype='<i4', offset=align, count=cnt).astype(np.int64)
            idxs = np.arange(align, align + cnt*4, 4, dtype=np.int64)
            res = vals + va + idxs + 4
            m = np.isin(res, tgt)
            for k in np.nonzero(m)[0]:
                off = int(idxs[k])
                if off < 1: continue
                op = buf[off-1]
                if op not in (0xE8, 0xE9): continue
                site = va + off - 1
                fn = t.find_func(site)
                out[hex(int(res[k]))].append((name, hex(site), hex(fn[0]) if fn else None))
    for k, v in out.items():
        print(f"== {k}: {len(v)} call sites")
        for x in v[:25]:
            print("   ", x)
    t.close()

if __name__ == "__main__":
    main()
