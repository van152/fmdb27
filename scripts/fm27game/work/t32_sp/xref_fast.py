#!/usr/bin/env python3
"""Fast cross-reference scanner over game_plugin.dll (all sections, RIP-relative disp32 + absolute qwords)."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(r"<fm27game>/scripts")))
from t25_re_toolkit import PluginToolkit


class XRef:
    def __init__(self, tk: PluginToolkit):
        self.tk = tk
        self.base = tk.image_base

    def refs_to(self, target_rva: int, limit: int = 200):
        """Find instructions with RIP-relative disp32 resolving to target_rva (both code and data use)."""
        tk = self.tk
        out = []
        for s in tk.secs:
            if s["rsz"] < 8:
                continue
            buf = tk.mm[s["rp"]: s["rp"] + s["rsz"]]
            n = len(buf)
            # scan disp32 at every byte offset using strided views
            for align in range(4):
                cnt = (n - align) // 4
                if cnt <= 0:
                    continue
                vals = np.frombuffer(buf, dtype="<i4", offset=align, count=cnt).astype(np.int64)
                idxs = np.arange(align, align + cnt * 4, 4, dtype=np.int64)
                m = np.nonzero(vals + s["va"] + idxs + 4 == target_rva)[0]
                for k in m:
                    off = int(idxs[k])
                    if off >= 1:
                        modrm = buf[off - 1]
                        if (modrm & 0xC7) == 0x05:
                            site = s["va"] + off - 3
                            fn = tk.find_func(site)
                            out.append({"site": site, "sec": s["name"],
                                        "func": fn[0] if fn else None})
                            if len(out) >= limit:
                                return out
        return out

    def abs_qword_refs(self, target_rva: int, limit: int = 200):
        tk = self.tk
        pat = struct.pack("<Q", self.base + target_rva)
        out = []
        for s in tk.secs:
            if s["rsz"] < 8:
                continue
            buf = tk.mm[s["rp"]: s["rp"] + s["rsz"]]
            pos = 0
            while True:
                pos = buf.find(pat, pos)
                if pos < 0:
                    break
                out.append({"site": s["va"] + pos, "sec": s["name"]})
                if len(out) >= limit:
                    return out
                pos += 8
        return out


if __name__ == "__main__":
    tk = PluginToolkit()
    x = XRef(tk)
    for a in sys.argv[1:]:
        t = int(a, 0)
        r = x.refs_to(t)
        q = x.abs_qword_refs(t)
        print(f"== target 0x{t:X}: {len(r)} rip-refs, {len(q)} abs-qwords")
        for h in r:
            print(f"   rip site=0x{h['site']:08X} sec={h['sec']} func=0x{h['func']:08X}" if h["func"]
                  else f"   rip site=0x{h['site']:08X} sec={h['sec']} (no func)")
        for h in q[:20]:
            print(f"   abs site=0x{h['site']:08X} sec={h['sec']}")
    tk.close()
