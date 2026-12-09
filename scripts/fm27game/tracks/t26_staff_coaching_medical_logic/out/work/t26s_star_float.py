#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T26-04: rank candidate coach-star functions by coaching-category coverage + float ops + constants."""
from __future__ import annotations
import json, re, sys
from pathlib import Path
sys.path.insert(0, r"<fm27game>/scripts")
from t25_re_toolkit import PluginToolkit
import capstone

WORK = Path(r"<fm27game>/tracks/t26_staff_coaching_medical_logic/out/work")
CAT = {0x32: "attacking", 0x33: "defending", 0x34: "fitness", 0x35: "possession",
       0x36: "technical", 0x37: "tactical", 0x2B: "goalkeeping", 0x43: "set_pieces"}


def main():
    cands = json.loads((WORK / "coach_star_candidates.json").read_text(encoding="utf-8"))
    tk = PluginToolkit()
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    rows = []
    for c in cands:
        if len(c["categories"]) < 6:
            continue
        frva = int(c["func"], 16)
        fn = tk.find_func(frva)
        if not fn:
            continue
        code = tk.read_rva(fn[0], min(fn[1] - fn[0], 0x4000))
        fl = 0
        divs = []
        consts = []
        attrs = set()
        for ins in md.disasm(code, tk.image_base + fn[0]):
            m = ins.mnemonic
            if "ss" in m or "sd" in m or "cvt" in m:
                fl += 1
                if m.startswith("div"):
                    divs.append(hex(ins.address - tk.image_base))
            if "rip" in ins.op_str:
                mm = re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
                if mm:
                    sign = 1 if mm.group(1) == "+" else -1
                    trva = (ins.address + ins.size + sign * int(mm.group(2), 16)) - tk.image_base
                    ann = tk.annotate_rip(trva)
                    if "f32=" in ann or "f64=" in ann:
                        consts.append(ann.split("u32=")[0].strip() or ann)
            if "[" in ins.op_str:
                for mo in re.finditer(r"\+\s*0x([0-9a-f]+)\]", ins.op_str):
                    v = int(mo.group(1), 16)
                    if v in CAT:
                        attrs.add(CAT[v])
        if fl >= 2 and len(attrs) >= 6:
            rows.append({"func": hex(fn[0]), "size": hex(fn[1] - fn[0]), "float_ops": fl,
                         "divisions": divs[:6], "attrs": sorted(attrs),
                         "consts": sorted(set(consts))[:10]})
    rows.sort(key=lambda r: (-len(r["consts"]), -r["float_ops"]))
    (WORK / "star_float_candidates.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("cands:", len(rows))
    for r in rows[:30]:
        print(r["func"], r["size"], "fl=", r["float_ops"], "div=", len(r["divisions"]),
              "attrs=", len(r["attrs"]), r["consts"][:5])
    tk.close()


if __name__ == "__main__":
    main()
