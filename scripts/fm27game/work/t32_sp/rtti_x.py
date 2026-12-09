#!/usr/bin/env python3
"""MSVC x64 RTTI parser for game_plugin.dll: COL -> TD name, vtables -> vfuncs, class hierarchy.
Fast numpy-based scan."""
from __future__ import annotations
import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(r"<fm27game>/scripts")))
from t25_re_toolkit import PluginToolkit


class Rtti2:
    def __init__(self, tk: PluginToolkit):
        self.tk = tk
        self.base = tk.image_base
        self.cols = []
        self.td_name = {}
        self.td_vt = {}
        self.vt_td = {}
        self._scan()

    def read(self, rva, n):
        return self.tk.read_rva(rva, n)

    def _name_of_td(self, td_rva):
        raw = self.read(td_rva + 16, 300)
        if not raw:
            return None
        e = raw.find(b"\x00")
        if e <= 0:
            return None
        return raw[:e].decode("latin1", "replace")

    def _scan(self):
        tk = self.tk
        cols = []
        for s in tk.secs:
            if s["rsz"] == 0:
                continue
            buf = tk.mm[s["rp"]: s["rp"] + s["rsz"]]
            arr = np.frombuffer(buf, dtype=np.uint8)
            # sig==1 little endian dwords at 4-byte alignment
            n4 = len(buf) // 4
            a4 = np.frombuffer(buf, dtype="<u4", count=n4)
            idxs = np.nonzero(a4 == 1)[0]
            for i in idxs:
                pos = int(i) * 4
                if pos + 24 > len(buf):
                    continue
                sig, off, cd, ptd, pclass, pself = struct.unpack_from("<IIIIII", buf, pos)
                col_rva = s["va"] + pos
                if pself != col_rva or not ptd or not pclass:
                    continue
                if not (0 < ptd < tk.size_of_image):
                    continue
                name = self._name_of_td(ptd)
                if name and name.startswith(".?A"):
                    cols.append({"col_rva": col_rva, "offset": off, "cd": cd,
                                 "td": ptd, "pclass": pclass, "name": name})
                    self.td_name[ptd] = name
        self.cols = cols
        # vtables
        col_va = np.array(sorted(self.base + c["col_rva"] for c in cols), dtype=np.uint64)
        col_of = {}
        for c in cols:
            col_of[self.base + c["col_rva"]] = c
        for s in tk.secs:
            if s["rsz"] < 16:
                continue
            n8 = s["rsz"] // 8
            a8 = np.frombuffer(tk.mm[s["rp"]: s["rp"] + n8 * 8], dtype="<u8")
            # positions where a8 value is in col_va
            mask = np.isin(a8, col_va)
            if not mask.any():
                continue
            for i in np.nonzero(mask)[0]:
                c = col_of[int(a8[i])]
                vt_rva = s["va"] + int(i) * 8 + 8
                vfuncs = []
                for k in range(80):
                    raw = tk.read_rva(vt_rva + k * 8, 8)
                    if not raw or len(raw) < 8:
                        break
                    q = struct.unpack("<Q", raw)[0]
                    r = q - self.base
                    if tk.is_exec_rva(r):
                        vfuncs.append(r)
                    else:
                        break
                self.td_vt.setdefault(c["td"], []).append(
                    {"vt_rva": vt_rva, "offset": c["offset"], "vfuncs": vfuncs})
                self.vt_td[vt_rva] = c["td"]

    def lookup(self, name):
        for td, nm in self.td_name.items():
            if nm == name:
                return td
        return None

    def bases(self, td):
        for c in self.cols:
            if c["td"] != td:
                continue
            raw = self.read(c["pclass"], 24)
            if not raw or len(raw) < 16:
                continue
            csig, attr, nbase, ptd = struct.unpack_from("<IIII", raw, 0)
            if csig != 0:
                continue
            out = []
            for i in range(nbase):
                b = self.read(ptd + i * 4, 4)
                if not b:
                    continue
                bd = struct.unpack("<I", b)[0]
                chd = self.read(bd, 40)
                if not chd or len(chd) < 20:
                    continue
                c2 = struct.unpack_from("<IIIII", chd, 0)
                nm = self.td_name.get(c2[3]) or self._name_of_td(c2[3])
                out.append({"chd_rva": bd, "num_contained": c2[2], "class": nm})
            return {"attr": hex(attr), "nbase": nbase, "bases": out}
        return None

    def dump(self, name):
        td = self.lookup(name)
        if not td:
            return {"name": name, "found": False}
        vts = []
        for v in self.td_vt.get(td, []):
            vts.append({"vt_rva": hex(v["vt_rva"]), "offset": v["offset"],
                        "vfuncs": [hex(x) for x in v["vfuncs"]]})
        return {"name": name, "found": True, "td_rva": hex(td),
                "vtables": vts, "hierarchy": self.bases(td)}


def main():
    tk = PluginToolkit()
    r = Rtti2(tk)
    args = sys.argv[1:] or [".?AVSET_PIECE_ROUTINE@simatch@@"]
    if args[0] == "--match":
        import re
        rx = re.compile(args[1], re.I)
        for nm in sorted(r.td_name.values()):
            if rx.search(nm):
                print(nm)
        tk.close()
        return
    if args[0] == "--json-out":
        import re
        rx = re.compile(args[1], re.I)
        out = {}
        for td, nm in sorted(r.td_name.items(), key=lambda x: x[1]):
            if rx.search(nm):
                out[nm] = r.dump(nm)
        Path(args[2]).write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(f"wrote {len(out)} classes -> {args[2]}")
        tk.close()
        return
    for a in args:
        if a == "--stat":
            print(json.dumps({"cols": len(r.cols), "tds": len(r.td_name),
                              "vtables": len(r.vt_td)}))
            continue
        print(json.dumps(r.dump(a), indent=2))
    tk.close()


if __name__ == "__main__":
    main()
