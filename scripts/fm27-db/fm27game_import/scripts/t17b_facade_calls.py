#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T17b: 门面区调用扫描 —— 219 个接口函数各自直接调用了哪些引擎函数

只在 RVA 0x1D0000-0x1F4000 这 141 KB 连续区里扫 call rel32，
统计每条 call 落在哪个已知函数体内（门面内）还是落到引擎正文（>16 MB）。
"""
import json
import mmap
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27 v27.0.1/fm_Data/Plugins/x86_64/game_plugin.dll")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tracks" / "t17_blackbox" / "out"
OUT.mkdir(parents=True, exist_ok=True)

exp = json.load((ROOT / "tracks/t16_game_plugin_pe/out/game_plugin_exports.json").open(encoding="utf-8"))["exports"]
bodies = sorted({r["real_body_rva"] for r in exp if r["real_body_rva"]})

f = open(DLL, "rb")
mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
e = struct.unpack_from("<I", mm, 0x3C)[0]
nsec = struct.unpack_from("<H", mm, e + 6)[0]
optsz = struct.unpack_from("<H", mm, e + 20)[0]
opt = e + 24
sh = opt + optsz
secs = []
for i in range(nsec):
    o = sh + i * 40
    nm = mm[o:o + 8].rstrip(b"\0").decode("latin1")
    vsz, va, rsz, rp = struct.unpack_from("<IIII", mm, o + 8)
    secs.append((nm, va, vsz, rp, rsz))


def r2o(rva):
    b = None
    for nm, va, vsz, rp, rsz in secs:
        if va <= rva < va + rsz and (b is None or va > b[1]):
            b = (nm, va, rp)
    return None if b is None else (b[2] + (rva - b[1]), b[0])


def owner(rva):
    """用 0xCC 对齐填充回溯真实函数起点（门面区里夹着大量非导出辅助函数）"""
    oo = r2o(rva)
    if oo is None:
        return None
    o = oo[0]
    p = mm.rfind(b"\xcc\xcc\xcc", max(o0, o - 0x2000), o)
    if p == -1:
        return None
    q = p
    while q < o and mm[q] == 0xCC:
        q += 1
    return LO + (q - o0)


LO, HI = 0x1D0000, 0x1F4000
o0, o1 = r2o(LO)[0], r2o(HI)[0]
name_of = {}
for r in exp:
    if r["real_body_rva"]:
        name_of.setdefault(r["real_body_rva"], r["name"])

calls = defaultdict(list)
allhits = 0
p = o0
while p < o1:
    if mm[p] == 0xE8:
        rel = struct.unpack_from("<i", mm, p + 1)[0]
        rva = LO + (p - o0)
        tgt = rva + 5 + rel
        if r2o(tgt):
            allhits += 1
            own = owner(rva)
            calls[own].append(tgt)
    p += 1

print("门面区 call 命中", allhits, "涉及函数", len(calls))
zone = Counter()
for own, ts in calls.items():
    for t in ts:
        if LO <= t < HI:
            zone["门面内"] += 1
        elif t < 0x1000000:
            zone["engine_low"] += 1
        else:
            zone["engine_high"] += 1
print("调用目标分布", dict(zone))

rows = []
for own, ts in sorted(calls.items(), key=lambda kv: -len(kv[1])):
    rows.append(dict(func=name_of.get(own, hex(own or 0)), rva=own, ncalls=len(ts),
                     targets=sorted(set(ts))[:40]))
print("\n调用最多的接口函数 Top 15:")
for r in rows[:15]:
    print(f"  {r['ncalls']:>3} 次  {str(r['func'])[:70]}")

(OUT / "facade_calls.json").write_text(json.dumps(dict(total=allhits, zone=dict(zone), rows=rows),
                                                 ensure_ascii=False, indent=2), encoding="utf-8")
mm.close()
f.close()
