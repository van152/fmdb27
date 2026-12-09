#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-04: functions reading DDM (0x1D determ, 0x1E discipline, 0x2F motivating) + one category attr."""
from __future__ import annotations
import json, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit

WORK = Path(r"<fm27game>/tracks/t26_staff_coaching_medical_logic/out/work")
DDM = {0x1D, 0x1E, 0x2F}
CAT = {0x2B, 0x32, 0x33, 0x34, 0x35, 0x36, 0x37, 0x43}


def main():
    tk = PluginToolkit()
    sec = next(s for s in tk.secs if s["name"] == ".xtext")
    buf = tk.mm[sec["rp"]:sec["rp"] + sec["rsz"]]
    base_va = sec["va"]
    n = len(buf)
    hits = defaultdict(set)
    for i in range(n - 4):
        b0 = buf[i]
        if b0 == 0x0F and buf[i + 1] in (0xB6, 0xBE):
            modrm = buf[i + 2]; oi = i + 3
        elif b0 in (0x8A, 0x0A, 0x38, 0x3A, 0x88):
            modrm = buf[i + 1]; oi = i + 2
        else:
            continue
        if (modrm >> 6) != 1 or (modrm & 7) == 4:
            continue
        disp = buf[oi]
        if disp in DDM or disp in CAT:
            fn = tk.find_func(base_va + i)
            if fn:
                hits[fn[0]].add(disp)
    rows = []
    for fn, offs in hits.items():
        d = offs & DDM
        c = offs & CAT
        if len(d) >= 2 and len(c) >= 1:
            f = tk.find_func(fn)
            rows.append({"func": hex(fn), "size": hex(f[1] - f[0]),
                         "ddm": sorted(hex(x) for x in d), "cats": sorted(hex(x) for x in c),
                         "n_cats": len(c)})
    rows.sort(key=lambda r: (r["n_cats"], int(r["size"], 16)))
    (WORK / "ddm_cat_candidates.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("cands:", len(rows))
    for r in rows[:40]:
        print(r["func"], r["size"], "ddm", r["ddm"], "cats", r["cats"])
    tk.close()


if __name__ == "__main__":
    main()
