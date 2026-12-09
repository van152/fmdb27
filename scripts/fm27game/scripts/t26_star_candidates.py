#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对同时访问 CA/PA/声望的函数做浮点特征评分，筛选星级计算候选。"""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from t25_re_toolkit import PluginToolkit
import capstone

WORK = Path(r"<fm27game>/tracks/t26_scouting_stars_reputation/out/work")
d = json.load(open(WORK / "offset_xref.json", encoding="utf-8"))
def fs(k): return set(d.get(k, {}).get("funcs", {}).keys())
capa = fs("player.current_ability")
pa = fs("player.potential_ability")
reps = set().union(*[fs(k) for k in ["player.home_rep", "player.current_rep", "player.world_rep"]])
cands = sorted(capa & pa & reps | (capa & pa), key=lambda x: int(x, 16))

tk = PluginToolkit()
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True
FLOAT_OPS = ("ss", "sd", "cvtsi", "cvt", "round", "divsd", "divss", "mulsd", "mulss", "addsd", "addss", "subsd", "subss", "comisd", "comiss")
rows = []
for frva in cands:
    fn = tk.find_func(int(frva, 16))
    if not fn:
        continue
    b, e = fn
    size = e - b
    if size > 0x3000 or size < 0x20:
        continue
    code = tk.read_rva(b, size)
    fl = 0
    consts = []
    nins = 0
    for ins in md.disasm(code, tk.image_base + b):
        nins += 1
        if any(x in ins.mnemonic for x in FLOAT_OPS):
            fl += 1
        if "rip" in ins.op_str:
            m = re.search(r"rip\s*([+-])\s*0x([0-9a-fA-F]+)", ins.op_str)
            if m:
                sign = 1 if m.group(1) == "+" else -1
                disp = int(m.group(2), 16) * sign
                trva = (ins.address + ins.size + disp) - tk.image_base
                ann = tk.annotate_rip(trva)
                if "f32=" in ann or "f64=" in ann:
                    consts.append(ann)
    if fl >= 3:
        rows.append({"func": frva, "size": hex(size), "nins": nins, "float_ops": fl,
                     "float_consts": sorted(set(consts))[:12]})
rows.sort(key=lambda r: (-r["float_ops"], int(r["size"], 16)))
for r in rows[:40]:
    print(f"{r['func']:>10} sz={r['size']:>7} fl={r['float_ops']:3d} consts={r['float_consts'][:6]}")
(WORK / "star_candidates.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
tk.close()
