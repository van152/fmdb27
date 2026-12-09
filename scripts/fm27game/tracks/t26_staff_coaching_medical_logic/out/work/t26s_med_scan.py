#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-04: functions reading physiotherapy(0x30) / sports_science(0x3F) / wwy(0x1C) with float math."""
from __future__ import annotations
import json, re, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit
import capstone

WORK = Path(r"<fm27game>/tracks/t26_staff_coaching_medical_logic/out/work")
TGT = {0x30: "physiotherapy", 0x3F: "sports_science", 0x1C: "wwy", 0x2B: "goalkeeping"}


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
        d = buf[oi]
        if d in TGT:
            fn = tk.find_func(base_va + i)
            if fn:
                hits[fn[0]].add(d)

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    rows = []
    for fn, offs in hits.items():
        if not (offs & {0x30, 0x3F}):
            continue
        f = tk.find_func(fn)
        size = f[1] - f[0]
        if size > 0x8000:
            continue
        code = tk.read_rva(f[0], min(size, 0x8000))
        fl = 0
        consts = []
        for ins in md.disasm(code, tk.image_base + f[0]):
            if any(x in ins.mnemonic for x in ("ss", "sd", "cvt")):
                fl += 1
            if "rip" in ins.op_str:
                m = re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
                if m:
                    sign = 1 if m.group(1) == "+" else -1
                    trva = (ins.address + ins.size + sign * int(m.group(2), 16)) - tk.image_base
                    ann = tk.annotate_rip(trva)
                    if "f32=" in ann or "f64=" in ann:
                        consts.append(ann)
        rows.append({"func": hex(f[0]), "size": hex(size), "attrs": sorted(TGT[o] for o in offs),
                     "float_ops": fl, "consts": sorted(set(consts))[:10]})
    rows.sort(key=lambda r: -r["float_ops"])
    (WORK / "medical_candidates.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("cands:", len(rows))
    for r in rows[:25]:
        print(r["func"], r["size"], r["attrs"], "fl=", r["float_ops"], r["consts"][:4])
    tk.close()


if __name__ == "__main__":
    main()
