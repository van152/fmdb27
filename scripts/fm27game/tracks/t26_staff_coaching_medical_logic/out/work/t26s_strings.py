#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-04 static: find ASCII/UTF16 strings in data sections; dump matches with RVAs."""
from __future__ import annotations
import json, re, sys
from pathlib import Path
sys.path.insert(0, r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit

WORK = Path(r"<fm27game>/tracks/t26_staff_coaching_medical_logic/out/work")

PATS = sys.argv[1:] or [
    "star_rating", "star rating", "Stars", "coaching_star", "training_star",
    "Goalkeeping", "goalkeeping", "Set Pieces", "set_pieces", "Attacking", "Defending",
    "Possession", "Tactical", "Technical", "Fitness", "Determination", "Discipline",
    "Motivating", "Man Management", "sports_science", "physiotherapy", "Sports Science",
    "Physiotherapy", "Head of Youth Development", "youth_development",
]


def main():
    tk = PluginToolkit()
    secs = [s for s in tk.secs if s["rsz"] and s["name"] in (".rdata", ".data", ".xdata", ".text", ".sdata", ".rodata", ".data2", ".xtext", ".text1", ".xcode")]
    if not secs:
        secs = [s for s in tk.secs if s["rsz"]]
    out = {}
    for pat in PATS:
        b = pat.encode("latin1")
        res = []
        for s in secs:
            buf = tk.mm[s["rp"]:s["rp"] + s["rsz"]]
            pos = 0
            while True:
                pos = buf.find(b, pos)
                if pos < 0:
                    break
                rva = s["va"] + pos
                res.append({"rva": hex(rva), "sec": s["name"]})
                pos += 1
                if len(res) > 80:
                    break
            if len(res) > 80:
                break
        out[pat] = res
        print(f"{pat!r:34s} {len(res):4d} {[r['rva'] for r in res[:6]]}")
    (WORK / "string_hits.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    tk.close()


if __name__ == "__main__":
    main()
