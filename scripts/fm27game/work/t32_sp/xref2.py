#!/usr/bin/env python3
"""XRef v2: rip-relative modrm disp32 + direct E8/E9 rel32 + absolute qword pointers."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(r"<fm27game>/scripts")))
from t25_re_toolkit import PluginToolkit


class XRef2:
    def __init__(self, tk: PluginToolkit):
        self.tk = tk
        self.base = tk.image_base
        self._bufs = {s["name"]: (s, tk.mm[s["rp"]: s["rp"] + s["rsz"]]) for s in tk.secs}

    def _scan(self, target_rva: int):
        tk = self.tk
        hits = []
        for name, (s, buf) in self._bufs.items():
            n = len(buf)
            if n < 8:
                continue
            # every disp32 aligned to 1 byte is expensive; use 4 offsets
            for align in range(4):
                cnt = (n - align - 4) // 4
                if cnt <= 0:
                    continue
                vals = np.frombuffer(buf, dtype="<i4", offset=align, count=cnt).astype(np.int64)
                offs = np.arange(align, align + cnt * 4, 4, dtype=np.int64)
                # both rip-relative modrm disp32 and E8/E9 rel32 compute target = next_insn + disp
                m = np.nonzero(vals + s["va"] + offs + 4 == target_rva)[0]
                for k in m:
                    off = int(offs[k])
                    if off < 1:
                        continue
                    prev = buf[off - 1]
                    if (prev & 0xC7) == 0x05:
                        hits.append({"kind": "rip", "site": s["va"] + off - 3,
                                     "sec": name})
                    elif prev == 0xE8:
                        hits.append({"kind": "call", "site": s["va"] + off - 1,
                                     "sec": name})
                    elif prev == 0xE9:
                        hits.append({"kind": "jmp", "site": s["va"] + off - 1,
                                     "sec": name})
        return hits

    def refs_to(self, target_rva: int):
        out = self._scan(target_rva)
        for h in out:
            fn = self.tk.find_func(h["site"])
            h["func"] = fn[0] if fn else None
        return out

    def abs_qword_refs(self, target_rva: int, limit: int = 200):
        pat = struct.pack("<Q", self.base + target_rva)
        out = []
        for name, (s, buf) in self._bufs.items():
            pos = 0
            while True:
                pos = buf.find(pat, pos)
                if pos < 0:
                    break
                fn = self.tk.find_func(s["va"] + pos)
                out.append({"site": s["va"] + pos, "sec": name,
                            "func": fn[0] if fn else None})
                if len(out) >= limit:
                    return out
                pos += 8
        return out


if __name__ == "__main__":
    tk = PluginToolkit()
    x = XRef2(tk)
    for a in sys.argv[1:]:
        t = int(a, 0)
        r = x.refs_to(t)
        print(f"== target 0x{t:X}: {len(r)} refs")
        for h in r:
            f = f"func=0x{h['func']:08X}" if h["func"] else "func=?"
            print(f"   {h['kind']:<9} site=0x{h['site']:08X} sec={h['sec']:<8} {f}")
    tk.close()
