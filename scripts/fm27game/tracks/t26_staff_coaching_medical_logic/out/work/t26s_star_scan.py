#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-04 static: find candidate coach-star functions reading the 6 coaching category attrs."""
from __future__ import annotations
import json, struct, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit

WORK = Path(r"<fm27game>/tracks/t26_staff_coaching_medical_logic/out/work")

CAT = {0x32: "attacking", 0x33: "defending", 0x34: "fitness", 0x35: "possession",
       0x36: "technical", 0x37: "tactical", 0x2B: "goalkeeping", 0x43: "set_pieces"}
WANT = {0x1D: "determination", 0x1E: "discipline?", 0x2F: "motivating", 0x14: "authority",
        0x1C: "wwy", 0x30: "physiotherapy", 0x3F: "sports_science"}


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
            modrm = buf[i + 2]
            oi = i + 3
        elif b0 in (0x8A, 0x0A, 0x38, 0x3A, 0x88):
            modrm = buf[i + 1]
            oi = i + 2
        else:
            continue
        if (modrm >> 6) != 1 or (modrm & 7) == 4:
            continue
        disp = buf[oi]
        if disp in CAT or disp in WANT:
            fn = tk.find_func(base_va + i)
            if fn:
                hits[fn[0]].add(disp)
    rows = []
    for fn, offs in hits.items():
        f = tk.find_func(fn)
        cats = [CAT[o] for o in offs if o in CAT]
        rows.append({"func": hex(fn), "size": hex(f[1] - f[0]),
                     "categories": sorted(cats),
                     "other": sorted(WANT[o] for o in offs if o in WANT)})
    rows.sort(key=lambda r: (-len(r["categories"]), -len(r["other"])))
    (WORK / "coach_star_candidates.json").write_text(json.dumps(rows[:200], indent=1), encoding="utf-8")
    print("funcs:", len(rows))
    for r in rows[:30]:
        print(r["func"], r["size"], len(r["categories"]), r["categories"], r["other"])
    tk.close()


if __name__ == "__main__":
    main()
