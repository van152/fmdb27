#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-04 static: find functions that read staff attribute byte-offsets (star rating / physio / sports sci)."""
from __future__ import annotations
import json, struct, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit

WORK = Path(r"<fm27game>/tracks/t26_staff_coaching_medical_logic/out/work")

# staff attribute byte offsets (layout.toml [staff.attributes] / [staff.ratings])
STAFF_OFF = {
    0x1D: "determination", 0x2B: "goalkeeping", 0x2C: "judging_ability", 0x2D: "judging_potential",
    0x2E: "people_management", 0x2F: "motivating", 0x30: "physiotherapy", 0x31: "tactical_knowledge",
    0x32: "attacking", 0x33: "defending", 0x34: "fitness", 0x35: "possession", 0x36: "technical",
    0x37: "tactical", 0x3C: "data_analysis", 0x3F: "sports_science", 0x41: "negotiating",
    0x42: "judging_staff", 0x43: "set_pieces",
    0x14: "authority", 0x1C: "working_with_youngsters",
}


def main():
    tk = PluginToolkit()
    sec = next(s for s in tk.secs if s["name"] == ".xtext")
    buf = tk.mm[sec["rp"]:sec["rp"] + sec["rsz"]]
    base_va = sec["va"]
    n = len(buf)
    # patterns: 0F B6 /r (movzx r32, r/m8) ; 0F BE /r (movsx) ; 8A /r (mov r8) ; 0F B7 word for ratings?
    # Only mod=01 (disp8) with reg!=4
    hits = defaultdict(set)
    for i in range(n - 4):
        b0 = buf[i]
        if b0 == 0x0F and buf[i+1] in (0xB6, 0xBE):
            modrm = buf[i+2]
        elif b0 in (0x8A, 0x0A, 0x38, 0x3A, 0x88):
            modrm = buf[i+1]
            i2 = i + 1
        else:
            continue
        mod = modrm >> 6
        rm = modrm & 7
        if mod != 1 or rm == 4:
            continue
        off_byte_i = i + 3 if b0 == 0x0F else i + 2
        disp = buf[off_byte_i]
        if disp in STAFF_OFF:
            rva = base_va + i
            fn = tk.find_func(rva)
            frva = fn[0] if fn else rva
            hits[frva].add(STAFF_OFF[disp])
    rows = []
    for fn, names in hits.items():
        f = tk.find_func(fn)
        size = (f[1] - f[0]) if f else 0
        rows.append({"func": hex(fn), "size": hex(size), "n_attrs": len(names),
                     "attrs": sorted(names)})
    rows.sort(key=lambda r: -r["n_attrs"])
    (WORK / "staff_attr_readers.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("total funcs:", len(rows))
    for r in rows[:25]:
        print(r["func"], r["size"], r["n_attrs"], ",".join(r["attrs"]))
    tk.close()


if __name__ == "__main__":
    main()
