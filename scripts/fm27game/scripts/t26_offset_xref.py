#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫描 .xtext 中访问指定结构偏移的指令，按函数聚类（纯静态 mmap）。"""
from __future__ import annotations
import json
import struct
import sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from t25_re_toolkit import PluginToolkit

# 目标偏移 (disp32 小端)
TARGETS = {
    0x25E: "player.home_rep",
    0x260: "player.current_rep",
    0x262: "player.world_rep",
    0x264: "player.current_ability",
    0x266: "player.potential_ability",
    0x234: "player.transfer_value",
    0x150: "player.positions",
    0x288: "player.person_block",
    0xA8:  "team.reputation",
    0xD4:  "person.home_rep",
    0xD6:  "person.current_rep",
    0xD8:  "person.world_rep",
}
# movsx/movzx word 0F BF / 0F B7 / mov word 66 8B / 66 89 前缀
PREFIXES = {b"\x0f\xbf": "movsx_w", b"\x0f\xb7": "movzx_w",
            b"\x66\x8b": "mov_w_load", b"\x66\x89": "mov_w_store",
            b"\x66\x3b": "cmp_w", b"\x66\x83": "op_w_imm"}


def main():
    tk = PluginToolkit()
    sec = next(s for s in tk.secs if s["name"] == ".xtext")
    buf = tk.mm[sec["rp"]:sec["rp"] + sec["rsz"]]
    base_va = sec["va"]
    disp_bytes = {struct.pack("<I", off): (off, name) for off, name in TARGETS.items()}
    hits = defaultdict(list)
    n = len(buf)
    # 扫描位置: prefix(2) + modrm(1) + disp32(4)
    for i in range(n - 7):
        pref = buf[i:i+2]
        if pref not in PREFIXES:
            continue
        modrm = buf[i+2]
        mod = modrm >> 6
        if mod != 2:  # 仅 disp32
            continue
        key = buf[i+3:i+7]
        if key in disp_bytes:
            off, name = disp_bytes[key]
            rva = base_va + i
            fn = tk.find_func(rva)
            frva = fn[0] if fn else rva
            hits[name].append({"site": hex(rva), "func": hex(frva),
                               "op": PREFIXES[pref], "off": hex(off)})
    out = {}
    for name, lst in sorted(hits.items()):
        funcs = defaultdict(list)
        for h in lst:
            funcs[h["func"]].append(h["site"])
        out[name] = {"total": len(lst), "funcs": {f: len(s) for f, s in sorted(funcs.items())}}
        print(f"{name:26s} sites={len(lst):5d} funcs={len(funcs)}")
    (Path(r"<fm27game>/tracks/t26_scouting_stars_reputation/out/work") / "offset_xref.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8")
    tk.close()


if __name__ == "__main__":
    main()
